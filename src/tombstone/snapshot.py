"""Safety snapshots and the git shadow branch used for auto-resurrection."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, Optional

SHADOW_BRANCH = "tombstone/shadow-backup"


@dataclass
class Snapshot:
    directory: Path
    files: Dict[str, str] = field(default_factory=dict)  # original abs path -> stored name

    def restore(self) -> None:
        for original, stored in self.files.items():
            shutil.copy2(self.directory / stored, original)


def take_snapshot(files: Iterable[Path], snapshots_dir: Path) -> Snapshot:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    directory = snapshots_dir / stamp
    directory.mkdir(parents=True, exist_ok=True)
    snap = Snapshot(directory)
    for i, f in enumerate(sorted({Path(p) for p in files})):
        stored = f"{i:03d}_{f.name}"
        shutil.copy2(f, directory / stored)
        snap.files[str(f)] = stored
    (directory / "manifest.json").write_text(json.dumps(snap.files, indent=2), encoding="utf-8")
    return snap


def _git(root: Path, *args: str) -> Optional[subprocess.CompletedProcess]:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        return None


def create_shadow_branch(root: Path) -> Optional[str]:
    """Create a branch at HEAD (no checkout, no working tree change). None if not a git repo."""
    inside = _git(root, "rev-parse", "--is-inside-work-tree")
    if not inside or inside.returncode != 0:
        return None
    head = _git(root, "rev-parse", "--verify", "HEAD")
    if not head or head.returncode != 0:
        return None
    name = SHADOW_BRANCH
    exists = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}")
    if exists and exists.returncode == 0:
        name = f"{SHADOW_BRANCH}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    made = _git(root, "branch", name)
    return name if made and made.returncode == 0 else None
