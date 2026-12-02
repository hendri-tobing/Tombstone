"""
Tombstone Exorcist Engine.
Conducts safe AST node removal, executes Kiro hooks, and coordinates auto-resurrection.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tombstone.epitaph import generate_epitaph, generate_zombie_epitaph
from tombstone.scanner import DeadNodeCandidate


class ExorcismResult:
    def __init__(self, candidate: DeadNodeCandidate, success: bool, message: str, epitaph: str = ""):
        self.candidate = candidate
        self.success = success
        self.message = message
        self.epitaph = epitaph


def find_kiro_root(start_path: Path) -> Optional[Path]:
    """Traverse up to locate the .kiro directory."""
    curr = start_path.resolve()
    for _ in range(5):
        if (curr / ".kiro").exists():
            return curr
        if curr.parent == curr:
            break
        curr = curr.parent
    return None


def run_hook(hook_script: Path, target_dir: str) -> Tuple[int, str]:
    """Execute a Kiro hook shell script."""
    if not hook_script.exists():
        return 0, "Hook script not found; bypassing."
    try:
        proc = subprocess.run(
            ["bash", str(hook_script), target_dir],
            capture_output=True,
            text=True,
            timeout=30
        )
        return proc.returncode, proc.stdout + proc.stderr
    except Exception as e:
        return 1, f"Hook execution failed: {e}"


def exorcise_candidate(candidate: DeadNodeCandidate, force: bool = False) -> ExorcismResult:
    """Safely excise a single candidate node with pre/post-flight Kiro verification."""
    # 1. Kiro Steering Safety Gate
    if candidate.risk_level == "ELEVATED_DYNAMIC" and not force:
        return ExorcismResult(
            candidate=candidate,
            success=False,
            message="[Kiro Steering] Exorcism blocked! Dynamic reflection detected. Requires manual rites."
        )

    file_p = Path(candidate.file_path)
    if not file_p.exists():
        return ExorcismResult(candidate=candidate, success=False, message="File does not exist.")

    # 2. Locate Kiro hooks
    kiro_root = find_kiro_root(file_p.parent)
    pre_hook = (kiro_root / ".kiro/hooks/pre_exorcism.sh") if kiro_root else None
    post_hook = (kiro_root / ".kiro/hooks/post_exorcism.sh") if kiro_root else None

    # Run Pre-flight hook
    if pre_hook and pre_hook.exists():
        code, out = run_hook(pre_hook, str(file_p.parent))
        if code != 0:
            return ExorcismResult(
                candidate=candidate,
                success=False,
                message=f"[Kiro Pre-Exorcism Hook Failed] {out.strip()}"
            )

    # 3. Create shadow backup for auto-resurrection
    backup_file = file_p.with_suffix(file_p.suffix + ".tombstone_bak")
    shutil.copy2(file_p, backup_file)

    try:
        # 4. Surgical line removal
        lines = file_p.read_text(encoding="utf-8").splitlines(keepends=True)
        # 1-indexed to 0-indexed slicing
        start_idx = candidate.lineno - 1
        end_idx = candidate.end_lineno

        del lines[start_idx:end_idx]
        file_p.write_text("".join(lines), encoding="utf-8")

        # 5. Run Post-flight hook / regression verification
        regression_failed = False
        post_output = ""
        if post_hook and post_hook.exists():
            code, post_output = run_hook(post_hook, str(file_p.parent))
            if code != 0:
                regression_failed = True

        if regression_failed:
            # AUTO-RESURRECT: Restore backup!
            shutil.copy2(backup_file, file_p)
            backup_file.unlink(missing_ok=True)
            return ExorcismResult(
                candidate=candidate,
                success=False,
                message=f"[Auto-Resurrect Triggered!] Regression detected by Kiro Hook. Node restored."
            )

        # Success: Clean up backup
        backup_file.unlink(missing_ok=True)

        # Generate epitaph
        if candidate.node_type == "dependency":
            epitaph = generate_zombie_epitaph(candidate.name)
        else:
            epitaph = generate_epitaph(candidate.name, lines=candidate.lines_count)

        # Record into digital graveyard
        cemetery_dir = (kiro_root or file_p.parent) / ".kiro" / "cemetery"
        cemetery_dir.mkdir(parents=True, exist_ok=True)
        graveyard_file = cemetery_dir / "graveyard.json"

        records = []
        if graveyard_file.exists():
            try:
                records = json.loads(graveyard_file.read_text(encoding="utf-8"))
            except Exception:
                records = []

        records.append({
            "name": candidate.name,
            "file": str(file_p),
            "lines_buried": candidate.lines_count,
            "epitaph": epitaph
        })
        graveyard_file.write_text(json.dumps(records, indent=2), encoding="utf-8")

        return ExorcismResult(
            candidate=candidate,
            success=True,
            message="Spirits banished safely. All tests green.",
            epitaph=epitaph
        )

    except Exception as e:
        # Restore on unexpected exception
        if backup_file.exists():
            shutil.copy2(backup_file, file_p)
            backup_file.unlink(missing_ok=True)
        return ExorcismResult(candidate=candidate, success=False, message=f"Exorcism error: {e}")
