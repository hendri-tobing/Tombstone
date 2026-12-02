"""Static analysis entry point."""

from __future__ import annotations

from pathlib import Path
from typing import Union

from tombstone.models import ScanResult
from tombstone.scanner.deps import scan_js_deps, scan_python_deps
from tombstone.scanner.files import project_root
from tombstone.scanner.pyscan import scan_python


def scan_repository(target: Union[str, Path]) -> ScanResult:
    """Scan a repository (or single file) for dead code and zombie dependencies."""
    root, explicit = project_root(target)
    py = scan_python(root, explicit)
    candidates = list(py.candidates)
    if explicit is None:
        candidates += scan_python_deps(root, py.imported_roots)
        candidates += scan_js_deps(root)
    candidates.sort(key=lambda c: (c.file, c.lineno, c.name))
    return ScanResult(
        root=str(root),
        candidates=candidates,
        files_scanned=py.files,
        total_lines=py.lines,
    )


__all__ = ["scan_repository"]
