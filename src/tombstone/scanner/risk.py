"""Dynamic reflection risk matrix.

Finds places where code is looked up by *name at runtime* (globals(), getattr(),
eval(), ...) and decides whether a statically unreferenced symbol could still be
reached through them. No project-specific naming patterns are hardcoded: the
matching is derived from the literal fragments of the lookup key.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

MIN_FRAGMENT = 3  # shorter literal fragments are too weak to be meaningful

_TEMPLATE_FIELD = re.compile(r"%[-#0 +]*\d*(?:\.\d+)?[sdrfxXi]|\{[^}]*\}")


@dataclass
class KeySpec:
    exact: Optional[str] = None
    prefix: str = ""
    suffix: str = ""
    opaque: bool = False

    def matches(self, name: str) -> bool:
        if self.opaque:
            return True
        if self.exact is not None:
            return name == self.exact
        if self.prefix and not name.startswith(self.prefix):
            return False
        if self.suffix and not name.endswith(self.suffix):
            return False
        return len(name) > len(self.prefix) + len(self.suffix)

    def describe(self) -> str:
        if self.opaque:
            return "a computed key"
        if self.exact is not None:
            return f"the key {self.exact!r}"
        parts = []
        if self.prefix:
            parts.append(f"prefix {self.prefix!r}")
        if self.suffix:
            parts.append(f"suffix {self.suffix!r}")
        return "a key with " + " and ".join(parts)


def _opaque() -> KeySpec:
    return KeySpec(opaque=True)


def _from_template(template: str) -> KeySpec:
    fields = list(_TEMPLATE_FIELD.finditer(template))
    if not fields:
        return KeySpec(exact=template)
    return _finish(KeySpec(prefix=template[: fields[0].start()], suffix=template[fields[-1].end():]))


def _finish(spec: KeySpec) -> KeySpec:
    if spec.exact is None and len(spec.prefix) + len(spec.suffix) < MIN_FRAGMENT:
        return _opaque()
    return spec


def analyze_key(node: Optional[ast.AST]) -> KeySpec:
    """Describe which names a lookup key expression can produce."""
    if node is None:
        return _opaque()
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return KeySpec(exact=node.value)
    if isinstance(node, ast.JoinedStr):
        if not any(isinstance(v, ast.FormattedValue) for v in node.values):
            return KeySpec(exact="".join(str(getattr(v, "value", "")) for v in node.values))
        prefix = suffix = ""
        first, last = node.values[0], node.values[-1]
        if isinstance(first, ast.Constant):
            prefix = str(first.value)
        if isinstance(last, ast.Constant):
            suffix = str(last.value)
        return _finish(KeySpec(prefix=prefix, suffix=suffix))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = analyze_key(node.left), analyze_key(node.right)
        if left.exact is not None and right.exact is not None:
            return KeySpec(exact=left.exact + right.exact)
        prefix = left.exact if left.exact is not None else left.prefix
        suffix = right.exact if right.exact is not None else right.suffix
        return _finish(KeySpec(prefix=prefix, suffix=suffix))
    if (
        isinstance(node, ast.BinOp)
        and isinstance(node.op, ast.Mod)
        and isinstance(node.left, ast.Constant)
        and isinstance(node.left.value, str)
    ):
        return _from_template(node.left.value)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
        and isinstance(node.func.value, ast.Constant)
        and isinstance(node.func.value.value, str)
    ):
        return _from_template(node.func.value.value)
    return _opaque()


@dataclass
class Site:
    """A runtime lookup by name."""

    scope: str  # "module": only names in the same module; "project": any object
    key: KeySpec
    lineno: int
    api: str


_NS_CALLS = {"globals", "locals"}
_GETATTR_CALLS = {"getattr", "setattr", "hasattr", "delattr"}
_EVAL_CALLS = {"eval", "exec"}
_NS_ACCESSORS = {"get", "pop", "setdefault", "__getitem__"}


def find_sites(tree: ast.AST) -> List[Site]:
    parents: Dict[int, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[id(child)] = parent

    sites: List[Site] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        fname = node.func.id
        if fname in _NS_CALLS and not node.args:
            parent = parents.get(id(node))
            key: Optional[ast.AST] = None
            if isinstance(parent, ast.Attribute) and parent.attr in _NS_ACCESSORS:
                grand = parents.get(id(parent))
                if isinstance(grand, ast.Call) and grand.args:
                    key = grand.args[0]
            elif isinstance(parent, ast.Subscript):
                key = parent.slice
            sites.append(Site("module", analyze_key(key), node.lineno, f"{fname}()"))
        elif fname in _GETATTR_CALLS:
            key = node.args[1] if len(node.args) >= 2 else None
            sites.append(Site("project", analyze_key(key), node.lineno, f"{fname}()"))
        elif fname in _EVAL_CALLS:
            sites.append(Site("module", _opaque(), node.lineno, f"{fname}()"))
    return sites


@dataclass
class ModuleFacts:
    """Per-module facts used for reflection decisions."""

    name: str
    is_test: bool
    sites: List[Site] = field(default_factory=list)
    # string constant -> set of unit qualnames (within this module) containing it
    strings: Dict[str, Set[str]] = field(default_factory=dict)


class ReflectionIndex:
    def __init__(self, modules: List[ModuleFacts]):
        self.modules = {m.name: m for m in modules}
        self.project_sites: List[Tuple[str, Site]] = [
            (m.name, s) for m in modules for s in m.sites if s.scope == "project"
        ]

    def evidence(
        self,
        name: str,
        module: str,
        unit: str = "",
        is_method: bool = False,
    ) -> Optional[str]:
        """Return a human readable reason when `name` could be reached dynamically."""
        # 1. The bare name appears as a string literal outside the symbol itself.
        for facts in self.modules.values():
            if facts.is_test:
                continue
            units = facts.strings.get(name)
            if units and not (facts.name == module and units <= {unit}):
                return f"its name appears as a string literal in {facts.name}"

        # 2. Lookups in the module's own namespace (globals()/locals()/eval()).
        mod = self.modules.get(module)
        if mod:
            for site in mod.sites:
                if site.scope == "module" and site.key.matches(name):
                    return (
                        f"{site.api} at line {site.lineno} of {module} can look it up "
                        f"with {site.key.describe()}"
                    )

        # 3. getattr()-style lookups anywhere in the project.
        for mod_name, site in self.project_sites:
            if site.key.opaque:
                if is_method:
                    return (
                        f"{site.api} at line {site.lineno} of {mod_name} uses a computed "
                        f"attribute name"
                    )
            elif site.key.matches(name):
                return (
                    f"{site.api} at line {site.lineno} of {mod_name} can look it up "
                    f"with {site.key.describe()}"
                )
        return None
