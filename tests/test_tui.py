import asyncio

from textual.widgets import DataTable, RichLog, Static

from tombstone.ui.app import TombstoneApp
from tombstone.ui.screens import EpitaphScreen, RitualScreen


async def until(pilot, predicate, timeout=60.0):
    waited = 0.0
    while not predicate():
        await pilot.pause(0.05)
        waited += 0.05
        assert waited < timeout, "timed out waiting for the TUI"


def run(coro):
    return asyncio.run(coro)


def test_crypt_lists_candidates_and_toggles(sandbox):
    async def scenario():
        app = TombstoneApp(str(sandbox))
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.loaded)
            table = app.query_one(DataTable)
            assert table.row_count == 13
            assert "Necrosis" in str(app.query_one("#status", Static).render())

            await pilot.press("space")
            assert len(app.selected) == 1
            await pilot.press("space")
            assert not app.selected

            await pilot.press("a")
            assert len(app.selected) == 11  # restless spirits are not auto-selected
            await pilot.press("q")

    run(scenario())


def test_epitaph_popup(sandbox):
    async def scenario():
        app = TombstoneApp(str(sandbox))
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.loaded)
            await pilot.press("v")
            assert isinstance(app.screen, EpitaphScreen)
            await pilot.press("escape")
            assert not isinstance(app.screen, EpitaphScreen)

    run(scenario())


def test_exorcise_without_selection_warns(sandbox):
    async def scenario():
        app = TombstoneApp(str(sandbox))
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.loaded)
            await pilot.press("e")
            assert not isinstance(app.screen, RitualScreen)

    run(scenario())


def _log_text(screen) -> str:
    log = screen.query_one("#ritual-log", RichLog)
    return "\n".join(line.text for line in log.lines)


def test_ritual_green_path(sandbox):
    async def scenario():
        app = TombstoneApp(str(sandbox))
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.loaded)
            await pilot.press("a", "e")
            await until(pilot, lambda: isinstance(app.screen, RitualScreen) and app.screen.done)
            screen = app.screen
            text = _log_text(screen)
            assert "[Hook]" in text and "baseline tests passed" in text
            assert "[Spec]" in text and "regression suite is green" in text
            assert screen.report and len(screen.report.buried) == 11
            await pilot.press("enter")
            await until(pilot, lambda: not isinstance(app.screen, RitualScreen) and app.loaded)
            assert app.query_one(DataTable).row_count == 2  # only the restless spirits remain
            assert not (sandbox / "legacy_billing.py").read_text().count("def normalize_amount")

    run(scenario())


def test_ritual_resurrects_when_the_ghost_fights_back(sandbox):
    async def scenario():
        app = TombstoneApp(str(sandbox), force=True)
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.loaded)
            for key, c in app.by_key.items():
                if c.name == "dynamic_dispatch_worker":
                    app.selected.add(key)
            await pilot.press("e")
            await until(pilot, lambda: isinstance(app.screen, RitualScreen) and app.screen.done)
            text = _log_text(app.screen)
            assert "The ghost fought back" in text
            assert [c.name for c, _ in app.screen.report.resurrected] == ["dynamic_dispatch_worker"]
            await pilot.press("escape")
        assert "def dynamic_dispatch_worker" in (sandbox / "haunted_app.py").read_text()

    run(scenario())
