"""Surgical removal of dead nodes and dependency entries.

All functions are pure text transforms: they take the original file text and the
candidates for that file, and return the new text. Writing and rollback are the
exorcist's job.
"""

from __future__ import annotations

import ast
import difflib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from tombstone.models import Candidate, Kind


class SurgeryError(Exception):
    """The file no longer matches what the scanner saw, or the edit would break it."""


@dataclass
class _Edit:
    start: int  # 0-based first line
    end: int  # 0-based exclusive
    node: Optional[ast.AST] = None
    replacement: Optional[List[str]] = None


def _delete_block(lines: List[str], start: int, end: int) -> None:
    """Delete lines[start:end] and normalise the blank lines left at the seam."""
    del lines[start:end]
    i = start - 1
    while i >= 0 and lines[i].strip() == "":
        i -= 1
    j = start
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    before, after = (start - 1) - i, j - start
    if i < 0 or j >= len(lines):
        gap = 0
    elif lines[i].rstrip().endswith(":"):
        gap = 0
    else:
        gap = max(before, after)
    lines[i + 1:j] = ["\n"] * gap
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"


def _is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _find_node(tree: ast.Module, cand: Candidate) -> ast.AST:
    leaf = cand.name.split(".")[-1]
    containers: List[List[ast.stmt]] = [tree.body]
    containers += [n.body for n in tree.body if isinstance(n, ast.ClassDef)]
    for body in containers:
        for node in body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.name != leaf:
                continue
            decs = [d.lineno for d in node.decorator_list]
            start = min([node.lineno] + decs)
            if start == cand.lineno and node.end_lineno == cand.end_lineno:
                return node
    raise SurgeryError(f"{cand.name} no longer matches {cand.file}:{cand.lineno} (stale scan)")


def _extend_over_comments(lines: List[str], start: int) -> int:
    while start > 0 and lines[start - 1].strip().startswith("#"):
        start -= 1
    return start


def apply_python(text: str, candidates: Iterable[Candidate]) -> str:
    cands = list(candidates)
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise SurgeryError(f"cannot parse file: {exc}") from exc
    lines = text.splitlines(keepends=True)
    edits: List[_Edit] = []
    removed_ids: Dict[int, _Edit] = {}

    imports: Dict[int, List[Candidate]] = defaultdict(list)
    for c in cands:
        if c.kind is Kind.IMPORT:
            imports[c.lineno].append(c)
            continue
        node = _find_node(tree, c)
        start = _extend_over_comments(lines, c.lineno - 1)
        edit = _Edit(start, c.end_lineno, node)
        edits.append(edit)
        removed_ids[id(node)] = edit

    for lineno, group in imports.items():
        stmt = next(
            (n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) and n.lineno == lineno),
            None,
        )
        if stmt is None:
            raise SurgeryError(f"no import statement at line {lineno} (stale scan)")
        names = {c.name for c in group}

        def bound(a: ast.alias, s: ast.stmt = stmt) -> str:
            if isinstance(s, ast.Import):
                return a.asname or a.name.split(".")[0]
            return a.asname or a.name

        kept = [a for a in stmt.names if bound(a) not in names]
        if len(kept) == len(stmt.names):
            raise SurgeryError(f"import at line {lineno} does not bind {sorted(names)} (stale scan)")
        if kept:
            stmt.names = kept
            indent = " " * stmt.col_offset
            repl = [indent + ast.unparse(stmt) + "\n"]
            edits.append(_Edit(stmt.lineno - 1, stmt.end_lineno or stmt.lineno, None, repl))
        else:
            edits.append(_Edit(stmt.lineno - 1, stmt.end_lineno or stmt.lineno))

    # A class whose whole body is removed needs a `pass`.
    for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
        body = [s for s in cls.body if not _is_docstring(s)]
        if body and all(id(s) in removed_ids for s in body):
            last = removed_ids[id(body[-1])]
            last.replacement = [" " * body[-1].col_offset + "pass\n"]

    for e in sorted(edits, key=lambda e: e.start, reverse=True):
        if e.replacement is not None:
            lines[e.start:e.end] = e.replacement
        else:
            _delete_block(lines, e.start, e.end)

    new_text = "".join(lines)
    try:
        ast.parse(new_text)
    except SyntaxError as exc:
        raise SurgeryError(f"edit would break the file: {exc}") from exc
    return new_text


def apply_requirements(text: str, candidates: Iterable[Candidate]) -> str:
    lines = text.splitlines(keepends=True)
    for c in sorted(candidates, key=lambda c: c.lineno, reverse=True):
        idx = c.lineno - 1
        if idx >= len(lines) or c.name.lower() not in lines[idx].lower():
            raise SurgeryError(f"{c.name} not found at line {c.lineno} (stale scan)")
        del lines[idx]
    return "".join(lines)


def apply_package_json(text: str, candidates: Iterable[Candidate]) -> str:
    lines = text.splitlines(keepends=True)
    for c in sorted(candidates, key=lambda c: c.lineno, reverse=True):
        idx = c.lineno - 1
        if idx >= len(lines) or f'"{c.name}"' not in lines[idx]:
            raise SurgeryError(f"{c.name} not found at line {c.lineno} (stale scan)")
        removed_has_comma = lines[idx].rstrip().endswith(",")
        del lines[idx]
        nxt = lines[idx].strip() if idx < len(lines) else ""
        if not removed_has_comma and nxt.startswith("}") and idx > 0:
            lines[idx - 1] = re.sub(r",(\s*)$", r"\1", lines[idx - 1])
    new_text = "".join(lines)
    try:
        json.loads(new_text)
    except ValueError as exc:
        raise SurgeryError(f"edit would break package.json: {exc}") from exc
    return new_text


def apply_to_text(path: str, text: str, candidates: List[Candidate]) -> str:
    """Dispatch to the right editor for this file."""
    if not candidates:
        return text
    first = candidates[0]
    if first.kind is Kind.DEPENDENCY:
        if first.ecosystem == "js":
            return apply_package_json(text, candidates)
        return apply_requirements(text, candidates)
    return apply_python(text, candidates)


def build_diff(path: str, old: str, new: str) -> str:
    name = Path(path).name
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{name}",
            tofile=f"b/{name}",
        )
    )
