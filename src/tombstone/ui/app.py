"""Screen A: the Crypt Inspection, an interactive gothic TUI built on Textual."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Set

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Static

from tombstone.exorcist import ExorcismReport
from tombstone.models import Candidate, Kind, RiskLevel, ScanResult
from tombstone.scanner import scan_repository
from tombstone.ui.screens import EpitaphScreen, RitualScreen
from tombstone.ui.theme import AMBER, BLOOD, ECTOPLASM

KIND_LABEL = {
    Kind.FUNCTION: "function", Kind.METHOD: "method", Kind.CLASS: "class",
    Kind.IMPORT: "import", Kind.DEPENDENCY: "package",
}
RISK_STYLE = {
    RiskLevel.SAFE: ("SAFE", ECTOPLASM),
    RiskLevel.ZOMBIE_DEP: ("ZOMBIE", BLOOD),
    RiskLevel.ELEVATED: ("RESTLESS", AMBER),
}


class TombstoneApp(App[None]):
    TITLE = "TOMBSTONE: the code exorcist"
    CSS = """
    Screen { background: #0b0b0b; }
    #banner { color: #00ff66; text-style: bold; text-align: center; padding: 1 0 0 0; }
    #status { color: #cccccc; padding: 0 2; height: auto; }
    #detail { color: #888888; padding: 0 2; height: 2; }
    DataTable { height: 1fr; margin: 0 1; background: #101010; }
    Footer { background: #1a1a1a; }
    """
    BINDINGS = [
        Binding("space", "toggle", "Toggle selection"),
        Binding("e", "exorcise", "Exorcise selected"),
        Binding("v", "epitaph", "View epitaph"),
        Binding("a", "select_safe", "Select all safe"),
        Binding("r", "rescan", "Rescan"),
        Binding("q", "quit", "Flee"),
    ]

    def __init__(self, target: str = ".", force: bool = False):
        super().__init__()
        self.target = str(Path(target).resolve())
        self.force = force
        self.result: Optional[ScanResult] = None
        self.selected: Set[str] = set()
        self.by_key: Dict[str, Candidate] = {}
        self.loaded = False

    # -- layout ---------------------------------------------------------------------
    def compose(self) -> ComposeResult:
        yield Static("T O M B S T O N E  :  T H E  C O D E  E X O R C I S T", id="banner")
        yield Static("Communing with the codebase...", id="status")
        yield DataTable(cursor_type="row", zebra_stripes=True, id="crypt")
        yield Static("", id="detail")
        yield Footer()

    async def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column(" ", key="sel", width=3)
        table.add_column("#", key="num", width=4)
        table.add_column("Type", key="type", width=10)
        table.add_column("Entity", key="name")
        table.add_column("Location", key="loc")
        table.add_column("Lines", key="lines", width=6)
        table.add_column("Risk", key="risk", width=9)
        await self.action_rescan()

    # -- data -----------------------------------------------------------------------
    async def action_rescan(self) -> None:
        self.loaded = False
        self.query_one("#status", Static).update("Communing with the codebase...")
        result = await asyncio.to_thread(scan_repository, self.target)
        self.result = result
        self.by_key = {c.key: c for c in result.candidates}
        self.selected &= set(self.by_key)
        self._fill_table()
        self.loaded = True

    def _fill_table(self) -> None:
        assert self.result is not None
        table = self.query_one(DataTable)
        table.clear()
        root = Path(self.result.root)
        for i, c in enumerate(self.result.candidates, start=1):
            label, color = RISK_STYLE[c.risk]
            table.add_row(
                self._mark(c.key), str(i), KIND_LABEL[c.kind], c.label, c.location(root),
                str(c.lines_count) if c.kind is not Kind.DEPENDENCY else "-",
                Text(label, style=f"bold {color}"), key=c.key,
            )
        self._update_status()

    def _mark(self, key: str) -> Text:
        return Text("[x]", style=f"bold {ECTOPLASM}") if key in self.selected else Text("[ ]", style="grey50")

    def _update_status(self) -> None:
        r = self.result
        if r is None:
            return
        if not r.candidates:
            text = "The crypt is peaceful. No restless spirits found."
        else:
            safe = sum(1 for c in r.candidates if c.risk is RiskLevel.SAFE)
            text = (
                f"Necrosis {r.necrosis_score}/100 | {safe} ghosts | {r.zombie_count} zombie packages | "
                f"{len(r.elevated)} restless | {len(self.selected)} selected"
            )
        self.query_one("#status", Static).update(text)

    def _current(self) -> Optional[Candidate]:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
        return self.by_key.get(row_key.value) if row_key.value else None

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        c = self.by_key.get(event.row_key.value or "")
        self.query_one("#detail", Static).update(c.reason if c else "")

    # -- actions --------------------------------------------------------------------
    def action_toggle(self) -> None:
        c = self._current()
        if c is None:
            return
        if c.key in self.selected:
            self.selected.discard(c.key)
        else:
            self.selected.add(c.key)
        self.query_one(DataTable).update_cell(c.key, "sel", self._mark(c.key))
        self._update_status()

    def action_select_safe(self) -> None:
        if self.result is None:
            return
        table = self.query_one(DataTable)
        for c in self.result.candidates:
            if c.risk is not RiskLevel.ELEVATED:
                self.selected.add(c.key)
                table.update_cell(c.key, "sel", self._mark(c.key))
        self._update_status()

    def action_epitaph(self) -> None:
        c = self._current()
        if c is not None:
            self.push_screen(EpitaphScreen(c))

    def action_exorcise(self) -> None:
        chosen: List[Candidate] = [self.by_key[k] for k in self.selected if k in self.by_key]
        if not chosen:
            self.notify("Select spirits with [Space] first.", severity="warning")
            return
        chosen.sort(key=lambda c: (c.file, c.lineno))
        self.push_screen(RitualScreen(self.target, chosen, self.force), self._after_ritual)

    async def _after_ritual(self, report: Optional[ExorcismReport]) -> None:
        self.selected.clear()
        await self.action_rescan()
