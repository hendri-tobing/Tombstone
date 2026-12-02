from typer.testing import CliRunner

from tombstone.cli import app

import pytest

import tombstone.cli as cli

runner = CliRunner()


@pytest.fixture(autouse=True)
def wide_console():
    cli.console.width = 200
    yield
    cli.console.width = None


def test_help_lists_commands():
    out = runner.invoke(app, ["--help"]).output
    for cmd in ("scan", "exorcise", "cemetery", "ui"):
        assert cmd in out


def test_scan_shows_ghosts_and_can_fail_ci(sandbox):
    res = runner.invoke(app, ["scan", str(sandbox)])
    assert res.exit_code == 0
    assert "calculate_tax_2021" in res.output and "Necrosis Score" in res.output
    assert runner.invoke(app, ["scan", str(sandbox), "--fail-on-safe"]).exit_code == 1


def test_scan_missing_path_is_a_clean_error(tmp_path):
    res = runner.invoke(app, ["scan", str(tmp_path / "nope")])
    assert res.exit_code == 2


def test_dry_run_then_exorcise_then_cemetery(sandbox):
    dry = runner.invoke(app, ["exorcise", str(sandbox), "--dry-run"])
    assert dry.exit_code == 0 and "calculate_tax_2021" in dry.output
    assert "[Hook]" not in dry.output

    res = runner.invoke(app, ["exorcise", str(sandbox), "--yes"])
    assert res.exit_code == 0, res.output
    assert "[Hook]" in res.output and "R.I.P." in res.output
    assert "restless spirits left untouched" in res.output

    yard = runner.invoke(app, ["cemetery", str(sandbox)])
    assert "11 spirits at rest" in yard.output

    clean = runner.invoke(app, ["scan", str(sandbox), "--fail-on-safe"])
    assert clean.exit_code == 0


def test_cemetery_empty(tmp_path):
    assert "No spirits" in runner.invoke(app, ["cemetery", str(tmp_path)]).output
