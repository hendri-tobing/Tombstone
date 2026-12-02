import json
import shutil
import subprocess
import sys
from pathlib import Path

from tombstone.exorcist import exorcise
from tombstone.models import Kind, RiskLevel
from tombstone.scanner import scan_repository


def pytest_ok(path: Path) -> bool:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(path), "-q", "-p", "no:cacheprovider",
         "-c", "/dev/null", "--rootdir", str(path)],
        capture_output=True, text=True,
    )
    return proc.returncode == 0


def test_sample_is_green_before_anything(sandbox):
    assert pytest_ok(sandbox)


def test_safe_exorcism_buries_and_keeps_tests_green(sandbox):
    result = scan_repository(sandbox)
    events = []
    report = exorcise(sandbox, result.candidates, on_event=lambda c, m: events.append((c, m)))

    assert report.ok and not report.baseline_failed
    assert len(report.buried) == 11
    assert {c.name for c in report.blocked} == {"on_refund", "dynamic_dispatch_worker"}
    assert report.tests_passed == 5
    assert pytest_ok(sandbox)

    after = {c.name for c in scan_repository(sandbox).candidates}
    assert after == {"on_refund", "dynamic_dispatch_worker"}

    text = (sandbox / "haunted_app.py").read_text()
    assert "calculate_tax_2021" not in text and "import zlib" not in text
    assert "lodash.template" not in (sandbox / "package.json").read_text()
    assert "pycryptodome" not in (sandbox / "requirements.txt").read_text()

    channels = [c for c, _ in events]
    assert channels.index("hook") < channels.index("spec")
    graveyard = json.loads((sandbox / ".kiro/cemetery/graveyard.json").read_text())
    assert len(graveyard) == 11 and all(r["epitaph"] for r in graveyard)
    assert list((sandbox / ".kiro/cemetery/snapshots").iterdir())


def test_forced_dynamic_spirit_is_auto_resurrected(sandbox):
    original = (sandbox / "haunted_app.py").read_text()
    result = scan_repository(sandbox)
    report = exorcise(sandbox, result.candidates, force=True)

    assert [c.name for c, _ in report.resurrected] == ["dynamic_dispatch_worker"]
    assert "dynamic_dispatch_worker" in (sandbox / "haunted_app.py").read_text()
    assert pytest_ok(sandbox)
    # everything else, including on_refund (nothing tests it), was still buried
    names = {c.name for c in report.buried}
    assert "calculate_tax_2021" in names and "on_refund" in names
    assert "dynamic_dispatch_worker" not in names
    assert (sandbox / ".kiro/cemetery/resurrections.log").read_text().count("dynamic_dispatch_worker") == 1
    assert (sandbox / "haunted_app.py").read_text() != original


def test_red_baseline_aborts_without_touching_files(sandbox):
    (sandbox / "test_broken.py").write_text("def test_red():\n    assert False\n")
    before = {p: p.read_text() for p in sandbox.glob("*.py")}
    report = exorcise(sandbox, scan_repository(sandbox).candidates)
    assert report.baseline_failed and not report.buried
    assert {p: p.read_text() for p in sandbox.glob("*.py")} == before


def test_dry_run_changes_nothing(sandbox):
    before = (sandbox / "haunted_app.py").read_text()
    report = exorcise(sandbox, scan_repository(sandbox).candidates, dry_run=True)
    assert report.dry_run and report.diffs
    assert (sandbox / "haunted_app.py").read_text() == before
    assert not (sandbox / ".kiro").exists()


def test_git_repo_gets_a_shadow_branch(sandbox):
    if shutil.which("git") is None:
        return
    def git(*a):
        return subprocess.run(["git", "-C", str(sandbox), *a], capture_output=True, text=True)
    git("init", "-q")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    report = exorcise(sandbox, scan_repository(sandbox).candidates)
    assert report.shadow_branch == "tombstone/shadow-backup"
    assert "tombstone/shadow-backup" in git("branch").stdout
