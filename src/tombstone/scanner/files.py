"""File discovery helpers shared by all scanners."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List, Tuple

IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "__pycache__",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "build", "dist",
    ".kiro", "site-packages", ".eggs",
}


def project_root(target: str | Path) -> Tuple[Path, List[Path] | None]:
    """Return (root_dir, explicit_files). explicit_files is set when target is a file."""
    p = Path(target).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Target path does not exist: {target}")
    if p.is_file():
        return p.parent, [p]
    return p, None


def iter_files(root: Path, suffixes: Iterable[str] = (), names: Iterable[str] = ()) -> List[Path]:
    """Walk root, skipping vendored/cache directories."""
    suffixes = tuple(suffixes)
    names = set(names)
    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in IGNORED_DIRS and not d.endswith(".egg-info")
        )
        for fn in sorted(filenames):
            if fn in names or (suffixes and fn.endswith(suffixes)):
                found.append(Path(dirpath) / fn)
    return found
