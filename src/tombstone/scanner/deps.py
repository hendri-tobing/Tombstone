"""Zombie dependency detection for requirements.txt and package.json."""

from __future__ import annotations

import json
import re
from importlib import metadata
from pathlib import Path
from typing import List, Optional, Set

from tombstone.models import Candidate, Kind, RiskLevel
from tombstone.scanner.files import iter_files

# Distribution name -> import name, for packages whose names differ.
PY_ALIASES = {
    "pyyaml": "yaml", "pillow": "PIL", "beautifulsoup4": "bs4", "scikit-learn": "sklearn",
    "opencv-python": "cv2", "opencv-python-headless": "cv2", "python-dateutil": "dateutil",
    "pyjwt": "jwt", "attrs": "attr", "protobuf": "google", "python-dotenv": "dotenv",
    "pymysql": "pymysql", "psycopg2-binary": "psycopg2", "msgpack-python": "msgpack",
    "pycryptodome": "Crypto", "python-jose": "jose", "pyserial": "serial",
}

# Tooling that is run, not imported.
PY_TOOLING = {
    "pytest", "coverage", "black", "flake8", "ruff", "mypy", "isort", "pylint", "tox",
    "pre-commit", "twine", "build", "wheel", "setuptools", "pip", "hatchling", "bandit",
    "pyright", "nox", "gunicorn", "uvicorn", "pip-tools", "poetry", "flit", "virtualenv",
}
PY_TOOLING_PREFIXES = ("pytest-", "types-", "flake8-", "mypy-", "pylint-")

_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(.*)$")


def _norm(name: str) -> str:
    return re.sub(r"[-.]+", "_", name).lower()


def _import_names(pkg: str) -> Set[str]:
    names = {_norm(pkg), _norm(pkg).split("_")[0] if "." in pkg else _norm(pkg)}
    if pkg.lower() in PY_ALIASES:
        names.add(PY_ALIASES[pkg.lower()].lower())
    try:
        dist = metadata.distribution(pkg)
        top = dist.read_text("top_level.txt")
        if top:
            names.update(t.strip().lower() for t in top.splitlines() if t.strip())
        elif dist.files:
            for f in dist.files:
                head = f.parts[0]
                if not head.endswith((".dist-info", ".egg-info")) and head != "..":
                    names.add(head.split(".")[0].lower())
    except Exception:
        pass
    return names


def scan_python_deps(root: Path, imported_roots: Set[str]) -> List[Candidate]:
    out: List[Candidate] = []
    for req in iter_files(root, suffixes=(".txt",)):
        if not req.name.startswith("requirements"):
            continue
        try:
            lines = req.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for idx, raw in enumerate(lines, start=1):
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith("-") or "://" in line or line.startswith("git+"):
                continue
            m = _REQ_LINE.match(line)
            if not m:
                continue
            pkg = m.group(1)
            lowered = pkg.lower()
            if lowered in PY_TOOLING or lowered.startswith(PY_TOOLING_PREFIXES):
                continue
            if _import_names(pkg) & imported_roots:
                continue
            out.append(Candidate(
                name=pkg,
                kind=Kind.DEPENDENCY,
                file=str(req),
                lineno=idx,
                end_lineno=idx,
                risk=RiskLevel.ZOMBIE_DEP,
                reason="Listed in requirements but never imported anywhere in the repository",
                ecosystem="python",
                detail=m.group(2).strip(),
            ))
    return out


# --------------------------------------------------------------------- JS
_JS_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
_JS_PATTERNS = [
    re.compile(r"""\b(?:require|import)\s*\(\s*['"`]([^'"`]+)['"`]\s*\)"""),
    re.compile(r"""\bfrom\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\bimport\s+['"]([^'"]+)['"]"""),
]
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_LINE_COMMENT = re.compile(r"^\s*//.*$", re.M)


def _package_of(specifier: str) -> Optional[str]:
    if specifier.startswith((".", "/")) or specifier.startswith("node:"):
        return None
    parts = specifier.split("/")
    if specifier.startswith("@"):
        return "/".join(parts[:2]) if len(parts) >= 2 else None
    return parts[0]


def _js_imports(directory: Path) -> Set[str]:
    found: Set[str] = set()
    for f in iter_files(directory, suffixes=_JS_SUFFIXES):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        text = _LINE_COMMENT.sub("", _BLOCK_COMMENT.sub("", text))
        for pat in _JS_PATTERNS:
            for m in pat.finditer(text):
                pkg = _package_of(m.group(1))
                if pkg:
                    found.add(pkg)
    return found


def _dependency_lines(lines: List[str]) -> dict:
    """Map dependency name -> 1-based line number inside the "dependencies" block."""
    result: dict = {}
    in_block = False
    for idx, line in enumerate(lines, start=1):
        if not in_block:
            if re.match(r'^\s*"dependencies"\s*:\s*\{\s*$', line):
                in_block = True
            continue
        if line.strip().startswith("}"):
            break
        m = re.match(r'^\s*"([^"]+)"\s*:', line)
        if m:
            result[m.group(1)] = idx
    return result


def scan_js_deps(root: Path) -> List[Candidate]:
    out: List[Candidate] = []
    for pkg_json in iter_files(root, names=("package.json",)):
        try:
            text = pkg_json.read_text(encoding="utf-8")
            data = json.loads(text)
        except (OSError, ValueError):
            continue
        deps = data.get("dependencies") or {}
        if not isinstance(deps, dict) or not deps:
            continue
        used = _js_imports(pkg_json.parent)
        positions = _dependency_lines(text.splitlines())
        for name, spec in deps.items():
            if name.startswith("@types/") or name in used or name not in positions:
                continue
            out.append(Candidate(
                name=name,
                kind=Kind.DEPENDENCY,
                file=str(pkg_json),
                lineno=positions[name],
                end_lineno=positions[name],
                risk=RiskLevel.ZOMBIE_DEP,
                reason='Listed in "dependencies" but never required or imported in any JS/TS file',
                ecosystem="js",
                detail=str(spec),
            ))
    return out
