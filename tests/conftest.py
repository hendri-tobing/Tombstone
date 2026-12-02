import shutil
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "haunted_repo"


@pytest.fixture
def sandbox(tmp_path):
    """A throwaway copy of the haunted repo (never mutate the real sample)."""
    dest = tmp_path / "haunted_repo"
    shutil.copytree(SAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", ".kiro", ".pytest_cache"))
    return dest
