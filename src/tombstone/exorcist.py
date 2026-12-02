"""The Exorcist engine.

Pipeline (driven by the artifacts in `.kiro/`):

    steering gate -> pre hook -> snapshot + shadow branch -> surgery (one batch)
        -> post hook -> green: cemetery | red: restore, then bisect per file/candidate
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from tombstone import surgery
from tombstone.cemetery import Cemetery
from tombstone.epitaph import generate_epitaph
from tombstone.models import Candidate, RiskLevel
from tombstone.scanner.files import project_root
from tombstone.snapshot import Snapshot, create_shadow_branch, take_snapshot

EventFn = Callable[[str, str], None]

PRE_HOOK = "pre_exorcism.sh"
POST_HOOK = "post_exorcism.sh"
HOOK_TIMEOUT = 600


@dataclass
class ExorcismReport:
    buried: List[Candidate] = field(default_factory=list)
    resurrected: List[Tuple[Candidate, str]] = field(default_factory=list)
    blocked: List[Candidate] = field(default_factory=list)
    epitaphs: Dict[str, str] = field(default_factory=dict)
    diffs: Dict[str, str] = field(default_factory=dict)
    baseline_failed: bool = False
    aborted_reason: str = ""
    snapshot_dir: Optional[Path] = None
    shadow_branch: Optional[str] = None
    tests_passed: Optional[int] = None
    dry_run: bool = False
    cemetery_dir: Optional[Path] = None

    @property
    def lines_buried(self) -> int:
        return sum(c.lines_count for c in self.buried if c.kind.value != "dependency")

    @property
    def ok(self) -> bool:
        return not self.baseline_failed and not self.aborted_reason and not self.resurrected


def find_kiro_dir(root: Path) -> Path:
    """The nearest `.kiro` directory at or above root (never the user's home)."""
    home = Path.home().resolve()
    for ancestor in [root, *root.parents]:
        if ancestor.resolve() == home:
            break
        if (ancestor / ".kiro").is_dir():
            return ancestor / ".kiro"
    return root / ".kiro"


def _hooks_dir(kiro_dir: Path) -> Optional[Path]:
    candidates = [kiro_dir / "hooks", Path(__file__).resolve().parents[2] / ".kiro" / "hooks"]
    for c in candidates:
        if (c / POST_HOOK).exists():
            return c
    return None


def _builtin_check(stage: str, target: Path) -> Tuple[int, str]:
    """Fallback when no hook scripts can be found: just run pytest."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(target), "-q", "--tb=short", "-p", "no:cacheprovider",
         "-c", os.devnull, "--rootdir", str(target)],
        capture_output=True, text=True, timeout=HOOK_TIMEOUT,
    )
    if proc.returncode in (0, 5):
        return 0, proc.stdout
    return (1 if stage == "pre" else 2), proc.stdout + proc.stderr


def run_hook(stage: str, hooks_dir: Optional[Path], target: Path) -> Tuple[int, str]:
    script = None if hooks_dir is None else hooks_dir / (PRE_HOOK if stage == "pre" else POST_HOOK)
    if script is None or not script.exists():
        return _builtin_check(stage, target)
    env = {**os.environ, "TOMBSTONE_PYTHON": sys.executable, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        proc = subprocess.run(
            ["bash", str(script), str(target)],
            capture_output=True, text=True, timeout=HOOK_TIMEOUT, env=env, cwd=str(target),
        )
    except subprocess.TimeoutExpired:
        return (1 if stage == "pre" else 2), "hook timed out"
    return proc.returncode, proc.stdout + proc.stderr


def _passed(output: str) -> Optional[int]:
    m = re.search(r"(\d+) passed", output)
    return int(m.group(1)) if m else None


def _tail(output: str, n: int = 6) -> str:
    return "\n".join(output.strip().splitlines()[-n:])


def exorcise(
    target: str | Path,
    candidates: List[Candidate],
    *,
    force: bool = False,
    dry_run: bool = False,
    on_event: Optional[EventFn] = None,
    kiro_dir: Optional[Path] = None,
) -> ExorcismReport:
    def emit(channel: str, message: str) -> None:
        if on_event:
            on_event(channel, message)

    root, _ = project_root(target)
    report = ExorcismReport(dry_run=dry_run)
    kiro = Path(kiro_dir) if kiro_dir else find_kiro_dir(root)
    cemetery = Cemetery(kiro)
    report.cemetery_dir = cemetery.directory
    hooks = _hooks_dir(kiro)

    # 1. Steering gate -------------------------------------------------------
    selected: List[Candidate] = []
    for c in candidates:
        if c.risk is RiskLevel.ELEVATED and not force:
            report.blocked.append(c)
            emit("steering", f"Refusing {c.name}: {c.reason}. Restless spirit, manual rites required.")
        else:
            selected.append(c)
    if not selected:
        emit("info", "Nothing safe to exorcise.")
        return report

    groups: "OrderedDict[str, List[Candidate]]" = OrderedDict()
    for c in selected:
        groups.setdefault(c.file, []).append(c)

    originals: Dict[str, str] = {}
    for f in groups:
        originals[f] = Path(f).read_text(encoding="utf-8")

    # Validate surgery up front; files whose edit cannot be built are skipped.
    cache: Dict[Tuple[str, Tuple[str, ...]], str] = {}

    def render(f: str, cands: List[Candidate]) -> str:
        key = (f, tuple(sorted(c.key for c in cands)))
        if key not in cache:
            cache[key] = surgery.apply_to_text(f, originals[f], cands)
        return cache[key]

    for f in list(groups):
        try:
            render(f, groups[f])
        except surgery.SurgeryError as exc:
            for c in groups.pop(f):
                report.resurrected.append((c, f"surgery refused: {exc}"))
                emit("spec", f"Surgery refused for {c.name}: {exc}")
    selected = [c for g in groups.values() for c in g]
    if not selected:
        return report

    if dry_run:
        for f, g in groups.items():
            report.diffs[f] = surgery.build_diff(f, originals[f], render(f, g))
        emit("spec", f"Dry run: {len(selected)} node(s) would be excised from {len(groups)} file(s).")
        report.buried = list(selected)
        return report

    # 2. Pre-flight hook ----------------------------------------------------------
    emit("hook", "Pre-exorcism rites: verifying the baseline test suite...")
    code, out = run_hook("pre", hooks, root)
    if code != 0:
        report.baseline_failed = True
        emit("error", f"Baseline tests fail, so nothing was touched.\n{_tail(out)}")
        return report
    report.tests_passed = _passed(out)
    emit("hook", f"Pre-exorcism rites: {report.tests_passed if report.tests_passed is not None else 'all'} baseline tests passed.")

    # 3. Snapshot + shadow branch --------------------------------------------------
    snap: Snapshot = take_snapshot([Path(f) for f in groups], cemetery.snapshots_dir)
    report.snapshot_dir = snap.directory
    report.shadow_branch = create_shadow_branch(root)
    emit("info", f"Snapshot sealed in {snap.directory}")
    if report.shadow_branch:
        emit("info", f"Shadow branch created: {report.shadow_branch}")

    def write_state(chosen: List[Candidate]) -> None:
        for f in groups:
            mine = [c for c in chosen if c.file == f]
            text = render(f, mine) if mine else originals[f]
            Path(f).write_text(text, encoding="utf-8")

    def verify(chosen: List[Candidate]) -> Tuple[bool, str]:
        write_state(chosen)
        code, output = run_hook("post", hooks, root)
        return code == 0, output

    try:
        # 4. One batch, one verification ------------------------------------------
        emit("spec", f"Excising {len(selected)} dead node(s) across {len(groups)} file(s)...")
        ok, out = verify(selected)
        accepted: List[Candidate]
        if ok:
            accepted = selected
            emit("hook", "Post-exorcism rites: regression suite is green.")
        else:
            emit("hook", "Post-exorcism rites: REGRESSION. The ghost fought back! Resurrecting everything...")
            snap.restore()
            reason = _tail(out, 4)
            accepted = []
            only_one_group = len(groups) == 1
            for f, group in groups.items():
                if not only_one_group:
                    emit("spec", f"Bisecting {Path(f).name}...")
                    good, out = verify(accepted + group)
                    if good:
                        accepted += group
                        continue
                    reason = _tail(out, 4)
                if len(group) == 1:
                    report.resurrected.append((group[0], reason))
                    continue
                for c in group:
                    good, out = verify(accepted + [c])
                    if good:
                        accepted.append(c)
                    else:
                        report.resurrected.append((c, _tail(out, 4)))
            write_state(accepted)
            for c, why in report.resurrected:
                emit("error", f"Auto-resurrected {c.name}: the tests need it.")
    except Exception as exc:  # never leave the repo half-edited
        snap.restore()
        report.aborted_reason = f"Exorcism error, everything restored: {exc}"
        emit("error", report.aborted_reason)
        return report

    # 5. Record the dead -------------------------------------------------------------
    report.buried = accepted
    entries = []
    for c in accepted:
        epitaph = generate_epitaph(c)
        report.epitaphs[c.key] = epitaph
        entries.append({
            "name": c.name,
            "kind": c.kind.value,
            "file": c.file,
            "lines_buried": c.lines_count if c.kind.value != "dependency" else 0,
            "risk": c.risk.value,
            "epitaph": epitaph,
        })
    cemetery.bury(entries)
    for c, why in report.resurrected:
        cemetery.log_resurrection(c.name, c.file, " | ".join(why.splitlines()[-2:]))

    if report.resurrected:
        emit("error", f"{len(report.resurrected)} node(s) preserved to protect the build.")
    if accepted:
        emit("info", f"ALL TESTS GREEN. {report.lines_buried} lines buried in {cemetery.graveyard_file}")
    return report
