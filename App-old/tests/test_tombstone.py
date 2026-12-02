import shutil
import tempfile
from pathlib import Path

from tombstone.scanner import scan_repository
from tombstone.exorcist import exorcise_candidate


def test_scanner_detects_dead_and_dynamic_nodes():
    app_dir = Path(__file__).resolve().parent.parent
    sample_repo = app_dir / "samples" / "haunted_repo"
    candidates = scan_repository(str(sample_repo))

    assert len(candidates) == 4
    names = {c.name: c for c in candidates}

    assert "calculate_tax_2021" in names
    assert names["calculate_tax_2021"].risk_level == "SAFE"

    assert "legacy_xml_backup_serializer" in names
    assert names["legacy_xml_backup_serializer"].risk_level == "SAFE"

    assert "dynamic_dispatch_worker" in names
    assert names["dynamic_dispatch_worker"].risk_level == "ELEVATED_DYNAMIC"

    assert "pycryptodome" in names
    assert names["pycryptodome"].risk_level == "ZOMBIE_DEP"


def test_exorcist_safely_purges_and_respects_steering_gates():
    app_dir = Path(__file__).resolve().parent.parent
    sample_repo = app_dir / "samples" / "haunted_repo"

    with tempfile.TemporaryDirectory() as tmp_dir:
        sandbox_repo = Path(tmp_dir) / "sandbox"
        shutil.copytree(sample_repo, sandbox_repo)

        candidates = scan_repository(str(sandbox_repo))
        safe_candidates = [c for c in candidates if c.risk_level == "SAFE"]
        safe_candidates.sort(key=lambda c: c.lineno, reverse=True)

        # 1. Safe candidates should be exorcised
        for c in safe_candidates:
            res = exorcise_candidate(c)
            assert res.success is True

        # 2. Dynamic candidate should be halted by Kiro Steering
        dyn_c = [c for c in candidates if c.risk_level == "ELEVATED_DYNAMIC"][0]
        res_dyn = exorcise_candidate(dyn_c, force=False)
        assert res_dyn.success is False
        assert "Dynamic reflection detected" in res_dyn.message
