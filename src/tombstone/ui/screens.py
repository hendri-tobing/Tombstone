"""Textual modal screens: the epitaph popup and the exorcism ritual."""

from __future__ import annotations

from typing import List, Optional

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import RichLog, Static

from tombstone.epitaph import generate_epitaph
from tombstone.exorcist import ExorcismReport, exorcise
from tombstone.models import Candidate
from tombstone.ui.graveyard_view import epitaph_text
from tombstone.ui.theme import AMBER, BLOOD, ECTOPLASM

CHANNEL_LABEL = {
    "hook": ("[Hook]", ECTOPLASM),
    "spec": ("[Spec]", ECTOPLASM),
    "steering": ("[Steering]", AMBER),
    "error": ("[Haunted]", BLOOD),
    "info": ("[Crypt]", "grey62"),
}


TOMBSTONE_ART = r"""
        .-------------.
      .'               '.
     /     R . I . P     \
    |                     |
    |_____________________|
"""


class EpitaphScreen(ModalScreen[None]):
    """Screen B: the epitaph popup."""

    BINDINGS = [
        Binding("escape", "dismiss_screen", "Close"),
        Binding("v", "dismiss_screen", "Close"),
        Binding("q", "dismiss_screen", "Close"),
    ]
    DEFAULT_CSS = """
    EpitaphScreen { align: center middle; background: rgba(0,0,0,0.7); }
    EpitaphScreen > Vertical {
        width: 70; height: auto; padding: 1 2; border: heavy grey; background: #151515;
    }
    EpitaphScreen #tomb-title { width: 100%; content-align: center middle; height: auto; }
    EpitaphScreen #tomb-hint { color: #888888; text-align: center; margin-top: 1; }
    """

    def __init__(self, candidate: Candidate):
        super().__init__()
        self.candidate = candidate

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(Text(TOMBSTONE_ART.strip("\n"), style="#9e9e9e"), id="tomb-title")
            yield Static(epitaph_text(self.candidate, generate_epitaph(self.candidate)), id="tomb-body")
            yield Static("[Esc] close", id="tomb-hint")

    def action_dismiss_screen(self) -> None:
        self.dismiss(None)


class RitualScreen(ModalScreen[Optional[ExorcismReport]]):
    """Screen C: the exorcism ritual with a live Kiro log."""

    BINDINGS = [
        Binding("escape", "close", "Return to the crypt"),
        Binding("enter", "close", "Return to the crypt"),
    ]
    DEFAULT_CSS = """
    RitualScreen { align: center middle; background: rgba(0,25,10,0.88); }
    RitualScreen > Vertical { width: 90%; height: 85%; border: heavy #00ff66; padding: 1 2; background: #0a120d; }
    RitualScreen #ritual-title { color: #00ff66; text-style: bold; text-align: center; }
    RitualScreen RichLog { height: 1fr; background: #0a120d; }
    RitualScreen #ritual-status { height: auto; margin-top: 1; text-style: bold; }
    """

    def __init__(self, target: str, candidates: List[Candidate], force: bool = False):
        super().__init__()
        self.target = target
        self.candidates = candidates
        self.force = force
        self.report: Optional[ExorcismReport] = None
        self.done = False

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("THE EXORCISM RITUAL", id="ritual-title")
            yield RichLog(id="ritual-log", wrap=True, markup=False, highlight=False)
            yield Static("Chanting...", id="ritual-status")

    def on_mount(self) -> None:
        self.run_worker(self._perform, thread=True, exclusive=True)

    # -- worker thread --------------------------------------------------
    def _perform(self) -> None:
        def on_event(channel: str, message: str) -> None:
            self.app.call_from_thread(self.write_event, channel, message)

        try:
            report = exorcise(self.target, self.candidates, force=self.force, on_event=on_event)
        except Exception as exc:  # surface instead of dying silently
            self.app.call_from_thread(self.write_event, "error", f"The ritual collapsed: {exc}")
            report = None
        self.app.call_from_thread(self.finish, report)

    # -- UI thread ------------------------------------------------------------
    def write_event(self, channel: str, message: str) -> None:
        label, color = CHANNEL_LABEL.get(channel, ("", "white"))
        line = Text()
        line.append(label + " ", style=f"bold {color}")
        line.append(message)
        self.query_one("#ritual-log", RichLog).write(line)

    def finish(self, report: Optional[ExorcismReport]) -> None:
        self.report = report
        self.done = True
        status = self.query_one("#ritual-status", Static)
        if report is None:
            status.update(Text("The ritual failed. Nothing was confirmed.", style=f"bold {BLOOD}"))
        elif report.baseline_failed:
            status.update(Text("Baseline tests are failing. Nothing was touched. [Enter] return", style=f"bold {BLOOD}"))
        elif report.resurrected:
            status.update(Text(
                f"The ghost fought back! {len(report.resurrected)} node(s) preserved. "
                f"{len(report.buried)} buried. [Enter] return", style=f"bold {AMBER}"))
        elif report.buried:
            status.update(Text(
                f"ALL TESTS GREEN. {report.lines_buried} lines buried in {report.cemetery_dir}. [Enter] return",
                style=f"bold {ECTOPLASM}"))
        else:
            status.update(Text("Nothing was buried. [Enter] return", style="bold grey62"))

    def action_close(self) -> None:
        if self.done:
            self.dismiss(self.report)
