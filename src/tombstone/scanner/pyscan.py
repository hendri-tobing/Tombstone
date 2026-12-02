"""Scope-aware static analysis for Python: reachability based dead code detection."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from tombstone.models import Candidate, Kind, RiskLevel
from tombstone.scanner.files import iter_files
from tombstone.scanner.risk import ModuleFacts, ReflectionIndex, find_sites

HARMLESS_DECORATORS = {
    "staticmethod", "classmethod", "property", "abstractmethod", "wraps", "lru_cache",
    "cache", "cached_property", "setter", "getter", "deleter", "dataclass", "overload",
    "final", "override", "total_ordering", "contextmanager", "asynccontextmanager",
}

Ref = Tuple[str, ...]  # ("s", module, name) | ("m", method_name)
UnitId = Tuple[str, str]  # (module, qualname)


@dataclass
class RawRefs:
    names: Set[str] = field(default_factory=set)
    chains: Set[Tuple[str, ...]] = field(default_factory=set)
    attrs: Set[str] = field(default_factory=set)
    strings: Set[str] = field(default_factory=set)


@dataclass
class Unit:
    uid: UnitId
    kind: str  # module | function | class | method
    node: Optional[ast.AST] = None
    class_node: Optional[ast.ClassDef] = None
    raw: RawRefs = field(default_factory=RawRefs)
    refs: Set[Ref] = field(default_factory=set)
    dunder_children: List[UnitId] = field(default_factory=list)

    @property
    def module(self) -> str:
        return self.uid[0]

    @property
    def qualname(self) -> str:
        return self.uid[1]


@dataclass
class ImportBinding:
    module: str  # absolute dotted module as written (relative imports resolved)
    symbol: Optional[str]  # None for `import x`


@dataclass
class ModuleInfo:
    name: str
    path: Path
    source: str
    tree: ast.Module
    is_test: bool
    is_init: bool
    imports: Dict[str, ImportBinding] = field(default_factory=dict)
    stars: List[str] = field(default_factory=list)
    units: Dict[str, Unit] = field(default_factory=dict)  # qualname -> unit
    all_names: Set[str] = field(default_factory=set)
    annotation_strings: Set[str] = field(default_factory=set)


@dataclass
class PyScanResult:
    candidates: List[Candidate]
    imported_roots: Set[str]
    files: int
    lines: int


def _is_test_file(path: Path) -> bool:
    n = path.name
    return n.startswith("test_") or n.endswith("_test.py") or n == "conftest.py"


def _module_name(root: Path, path: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or path.parent.name


def _decorator_name(dec: ast.AST) -> str:
    node = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return "?"


def _unusual_decorators(node: ast.AST) -> List[str]:
    decs = getattr(node, "decorator_list", [])
    return [d for d in (_decorator_name(x) for x in decs) if d not in HARMLESS_DECORATORS]


def _start_line(node: ast.AST) -> int:
    decs = getattr(node, "decorator_list", [])
    return min([node.lineno] + [d.lineno for d in decs])  # type: ignore[attr-defined]


def _collect_raw(nodes: List[ast.AST], collect_strings: bool = True) -> RawRefs:
    raw = RawRefs()
    for root in nodes:
        skip: Set[int] = set()
        for sub in ast.walk(root):
            if isinstance(sub, ast.Expr) and isinstance(sub.value, ast.Constant):
                skip.add(id(sub.value))  # docstrings and bare strings
            if isinstance(sub, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "__all__" for t in sub.targets
            ):
                for inner in ast.walk(sub.value):
                    skip.add(id(inner))
        for sub in ast.walk(root):
            if isinstance(sub, ast.Name):
                raw.names.add(sub.id)
            elif isinstance(sub, ast.Attribute):
                raw.attrs.add(sub.attr)
                chain = [sub.attr]
                cur: ast.AST = sub.value
                while isinstance(cur, ast.Attribute):
                    chain.append(cur.attr)
                    cur = cur.value
                if isinstance(cur, ast.Name):
                    chain.append(cur.id)
                    raw.chains.add(tuple(reversed(chain)))
            elif (
                collect_strings
                and isinstance(sub, ast.Constant)
                and isinstance(sub.value, str)
                and id(sub) not in skip
            ):
                raw.strings.add(sub.value)
    return raw


def _resolve_relative(module: str, is_init: bool, level: int, name: Optional[str]) -> str:
    if level == 0:
        return name or ""
    parts = module.split(".")
    if not is_init:
        parts = parts[:-1]
    if level > 1:
        parts = parts[: max(0, len(parts) - (level - 1))]
    base = ".".join(parts)
    if name:
        return f"{base}.{name}" if base else name
    return base


def _extract_all(tree: ast.Module) -> Set[str]:
    names: Set[str] = set()
    for stmt in tree.body:
        value = None
        if isinstance(stmt, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in stmt.targets
        ):
            value = stmt.value
        elif (
            isinstance(stmt, ast.AugAssign)
            and isinstance(stmt.target, ast.Name)
            and stmt.target.id == "__all__"
        ):
            value = stmt.value
        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            for elt in value.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    names.add(elt.value)
    return names


def _annotation_strings(tree: ast.AST) -> Set[str]:
    out: Set[str] = set()
    anns: List[ast.AST] = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            anns += [a.annotation for a in n.args.args + n.args.kwonlyargs + n.args.posonlyargs if a.annotation]
            if n.returns:
                anns.append(n.returns)
        elif isinstance(n, ast.AnnAssign):
            anns.append(n.annotation)
    for ann in anns:
        for sub in ast.walk(ann):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                out.update(re.findall(r"[A-Za-z_]\w*", sub.value))
    return out


def _build_units(info: ModuleInfo) -> None:
    mod = info.name
    module_nodes: List[ast.AST] = []
    units = info.units
    module_unit = Unit((mod, "<module>"), "module")
    units["<module>"] = module_unit

    def register(unit: Unit, container_nodes: List[ast.AST]) -> None:
        old = units.get(unit.qualname)
        if old is not None and old.node is not None:
            container_nodes.append(old.node)  # redefinition: earlier def stays alive
        units[unit.qualname] = unit

    class_extra: Dict[str, List[ast.AST]] = {}
    for stmt in info.tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            register(Unit((mod, stmt.name), "function", stmt), module_nodes)
        elif isinstance(stmt, ast.ClassDef):
            cu = Unit((mod, stmt.name), "class", stmt)
            register(cu, module_nodes)
            extra: List[ast.AST] = [*stmt.decorator_list, *stmt.bases, *stmt.keywords]
            for item in stmt.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q = f"{stmt.name}.{item.name}"
                    mu = Unit((mod, q), "method", item, stmt)
                    register(mu, extra)
                    if item.name.startswith("__") and item.name.endswith("__"):
                        cu.dunder_children.append(mu.uid)
                else:
                    extra.append(item)
            class_extra[stmt.name] = extra
        else:
            module_nodes.append(stmt)

    for q, u in units.items():
        if u.kind == "function":
            u.raw = _collect_raw([u.node])  # type: ignore[list-item]
        elif u.kind == "method":
            u.raw = _collect_raw([u.node])  # type: ignore[list-item]
        elif u.kind == "class":
            u.raw = _collect_raw(class_extra.get(u.qualname, []))
    # earlier duplicate definitions were appended to module_nodes / class extras
    module_unit.raw = _collect_raw(module_nodes)


def _collect_imports(info: ModuleInfo) -> None:
    for node in ast.walk(info.tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                bound = a.asname or a.name.split(".")[0]
                target = a.name if a.asname else a.name.split(".")[0]
                info.imports.setdefault(bound, ImportBinding(target, None))
        elif isinstance(node, ast.ImportFrom):
            module = _resolve_relative(info.name, info.is_init, node.level, node.module)
            for a in node.names:
                if a.name == "*":
                    info.stars.append(module)
                else:
                    info.imports.setdefault(a.asname or a.name, ImportBinding(module, a.name))


class Project:
    def __init__(self, root: Path, modules: List[ModuleInfo]):
        self.root = root
        self.modules: Dict[str, ModuleInfo] = {m.name: m for m in modules}
        self._suffix: Dict[str, List[str]] = {}
        for m in modules:
            parts = m.name.split(".")
            for i in range(len(parts)):
                self._suffix.setdefault(".".join(parts[i:]), []).append(m.name)

    def resolve_modules(self, dotted: str) -> List[ModuleInfo]:
        """All project modules an import could mean.

        An exact match wins. Otherwise every module whose dotted name ends with the
        import path is returned: when two projects share a module name we must not
        guess, we treat both as referenced (the safe direction).
        """
        if not dotted:
            return []
        if dotted in self.modules:
            return [self.modules[dotted]]
        return [self.modules[n] for n in self._suffix.get(dotted, [])]

    def resolve_symbol(self, module: ModuleInfo, name: str, depth: int = 0) -> List[Tuple[str, str]]:
        """Follow re-exports until we find where a top-level name is defined."""
        if name in module.units and module.units[name].kind != "module":
            return [(module.name, name)]
        if depth > 5:
            return []
        binding = module.imports.get(name)
        hits: List[Tuple[str, str]] = []
        if binding and binding.symbol:
            for target in self.resolve_modules(binding.module):
                hits += self.resolve_symbol(target, binding.symbol, depth + 1)
        return hits


def _resolve_refs(project: Project, info: ModuleInfo) -> None:
    for unit in info.units.values():
        refs = unit.refs
        raw = unit.raw
        for name in raw.names:
            if name in info.units and info.units[name].kind in ("function", "class"):
                refs.add(("s", info.name, name))
                continue
            binding = info.imports.get(name)
            if binding and binding.symbol:
                for target in project.resolve_modules(binding.module):
                    for mod, sym in project.resolve_symbol(target, binding.symbol):
                        refs.add(("s", mod, sym))
        for attr in raw.attrs:
            refs.add(("m", attr))
        for chain in raw.chains:
            binding = info.imports.get(chain[0])
            if not binding:
                continue
            if binding.symbol is None:
                full = binding.module.split(".") + list(chain[1:])
            else:
                sub = f"{binding.module}.{binding.symbol}" if binding.module else binding.symbol
                if not project.resolve_modules(sub):
                    continue
                full = sub.split(".") + list(chain[1:])
            for i in range(len(full) - 1, 0, -1):
                targets = project.resolve_modules(".".join(full[:i]))
                if targets:
                    for target in targets:
                        for mod, sym in project.resolve_symbol(target, full[i]):
                            refs.add(("s", mod, sym))
                    break
        if unit.kind == "module":
            for star in info.stars:
                for target in project.resolve_modules(star):
                    for q, u in target.units.items():
                        if u.kind in ("function", "class"):
                            refs.add(("s", target.name, q))


def _entry_points(root: Path) -> Set[str]:
    names: Set[str] = set()
    for fname in ("pyproject.toml", "setup.cfg", "setup.py"):
        p = root / fname
        if p.exists():
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            for m in re.finditer(r"([\w.]+):(\w+)", text):
                names.add(f"{m.group(1)}:{m.group(2)}")
    return names


def scan_python(root: Path, explicit: Optional[List[Path]] = None) -> PyScanResult:
    files = explicit if explicit is not None else iter_files(root, suffixes=(".py",))
    modules: List[ModuleInfo] = []
    total_lines = 0
    imported_roots: Set[str] = set()
    for path in files:
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            continue
        total_lines += source.count("\n") + 1
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imported_roots.update(a.name.split(".")[0].lower() for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                imported_roots.add(n.module.split(".")[0].lower())
        info = ModuleInfo(
            name=_module_name(root, path),
            path=path,
            source=source,
            tree=tree,
            is_test=_is_test_file(path),
            is_init=path.name == "__init__.py",
        )
        info.all_names = _extract_all(tree)
        info.annotation_strings = _annotation_strings(tree)
        _collect_imports(info)
        _build_units(info)
        modules.append(info)

    project = Project(root, modules)
    for info in modules:
        _resolve_refs(project, info)

    # ---- reachability -------------------------------------------------
    all_units: Dict[UnitId, Unit] = {}
    methods_by_name: Dict[str, List[Unit]] = {}
    for info in modules:
        for u in info.units.values():
            all_units[u.uid] = u
            if u.kind == "method":
                methods_by_name.setdefault(u.qualname.split(".")[-1], []).append(u)

    def reach(extra_roots: List[UnitId]) -> Set[UnitId]:
        stack: List[UnitId] = list(extra_roots)
        for info in modules:
            stack.append((info.name, "<module>"))
            if info.is_test:
                stack.extend(u.uid for u in info.units.values())
            for n in info.all_names:
                if n in info.units:
                    stack.append((info.name, n))
        eps = _entry_points(root)
        for ep in eps:
            mod_part, func = ep.split(":", 1)
            for target in project.resolve_modules(mod_part):
                if func in target.units:
                    stack.append((target.name, func))
        seen: Set[UnitId] = set()
        while stack:
            uid = stack.pop()
            if uid in seen or uid not in all_units:
                continue
            seen.add(uid)
            u = all_units[uid]
            stack.extend(u.dunder_children)
            for ref in u.refs:
                if ref[0] == "s":
                    stack.append((ref[1], ref[2]))
                else:
                    stack.extend(m.uid for m in methods_by_name.get(ref[1], []))
        return seen

    alive = reach([])

    # ---- callers count (references coming from any other unit) --------
    callers: Dict[UnitId, Set[UnitId]] = {}
    for u in all_units.values():
        for ref in u.refs:
            targets = (
                [(ref[1], ref[2])] if ref[0] == "s" else [m.uid for m in methods_by_name.get(ref[1], [])]
            )
            for t in targets:
                if t != u.uid:
                    callers.setdefault(t, set()).add(u.uid)

    # ---- risk assessment ----------------------------------------------
    facts: List[ModuleFacts] = []
    for info in modules:
        mf = ModuleFacts(info.name, info.is_test, find_sites(info.tree))
        for u in info.units.values():
            for s in u.raw.strings:
                mf.strings.setdefault(s, set()).add(u.qualname)
        facts.append(mf)
    reflection = ReflectionIndex(facts)

    dead: List[Unit] = []
    for info in modules:
        if info.is_test:
            continue
        for u in info.units.values():
            if u.kind in ("function", "class", "method") and u.uid not in alive:
                dead.append(u)
    reasons: Dict[UnitId, str] = {}
    elevated: Set[UnitId] = set()
    for u in dead:
        why = _static_risk(u, project) or reflection.evidence(
            u.qualname.split(".")[-1], u.module, u.qualname, is_method=u.kind == "method"
        )
        if why:
            elevated.add(u.uid)
            reasons[u.uid] = why

    alive2 = reach(list(elevated))
    candidates: List[Candidate] = []
    for u in dead:
        node = u.node
        assert node is not None
        info = project.modules[u.module]
        kind = {"function": Kind.FUNCTION, "class": Kind.CLASS, "method": Kind.METHOD}[u.kind]
        if u.uid in elevated:
            risk, reason = RiskLevel.ELEVATED, f"Might be alive: {reasons[u.uid]}"
        elif u.uid in alive2:
            continue  # only reachable through an elevated (maybe-alive) symbol
        else:
            risk = RiskLevel.SAFE
            reason = "Unreachable from any entry point, module code, or test"
        candidates.append(Candidate(
            name=u.qualname,
            kind=kind,
            file=str(info.path),
            lineno=_start_line(node),
            end_lineno=node.end_lineno or node.lineno,  # type: ignore[attr-defined]
            risk=risk,
            reason=reason,
            callers=len(callers.get(u.uid, set())),
        ))

    # A method of a class that is itself being buried needs no separate entry.
    class_cands = {(Path(c.file), c.name) for c in candidates if c.kind is Kind.CLASS}
    candidates = [
        c for c in candidates
        if not (c.kind is Kind.METHOD and (Path(c.file), c.name.split(".")[0]) in class_cands)
    ]

    candidates.extend(_ghost_imports(modules, reflection))
    return PyScanResult(candidates, imported_roots, len(modules), total_lines)


def _static_risk(u: Unit, project: Project) -> Optional[str]:
    node = u.node
    odd = _unusual_decorators(node) if node is not None else []
    if odd:
        return f"decorated with @{odd[0]}, which may register it with a framework"
    if u.kind == "class" and isinstance(node, ast.ClassDef):
        if any(k.arg == "metaclass" for k in node.keywords):
            return "uses a custom metaclass"
    if u.kind == "method" and u.class_node is not None and u.class_node.bases:
        return "its class has base classes, so it may override an inherited interface"
    return None


def _ghost_imports(modules: List[ModuleInfo], reflection: ReflectionIndex) -> List[Candidate]:
    out: List[Candidate] = []
    for info in modules:
        if info.is_init or info.is_test:
            continue
        used: Set[str] = set(info.annotation_strings) | set(info.all_names)
        for u in info.units.values():
            used |= u.raw.names
        lines = info.source.splitlines()
        for stmt in info.tree.body:
            if not isinstance(stmt, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(stmt, ast.ImportFrom) and (stmt.module == "__future__"):
                continue
            line_text = lines[stmt.lineno - 1] if stmt.lineno - 1 < len(lines) else ""
            if "noqa" in line_text or "tombstone: keep" in line_text:
                continue
            for alias in stmt.names:
                if alias.name == "*":
                    continue
                if isinstance(stmt, ast.Import):
                    bound = alias.asname or alias.name.split(".")[0]
                    detail = f"import {alias.name}" + (f" as {alias.asname}" if alias.asname else "")
                else:
                    bound = alias.asname or alias.name
                    mod = "." * stmt.level + (stmt.module or "")
                    detail = f"from {mod} import {alias.name}" + (
                        f" as {alias.asname}" if alias.asname else ""
                    )
                if bound in used:
                    continue
                why = reflection.evidence(bound, info.name, "<module>")
                risk = RiskLevel.ELEVATED if why else RiskLevel.SAFE
                out.append(Candidate(
                    name=bound,
                    kind=Kind.IMPORT,
                    file=str(info.path),
                    lineno=stmt.lineno,
                    end_lineno=stmt.end_lineno or stmt.lineno,
                    risk=risk,
                    reason=f"Might be alive: {why}" if why else "Imported but never used in this module",
                    detail=detail,
                ))
    return out
