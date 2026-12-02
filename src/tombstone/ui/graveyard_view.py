"""Rich renderers shared by the CLI and the Textual TUI."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from tombstone.epitaph import generate_epitaph
from tombstone.models import Candidate, Kind, RiskLevel, ScanResult
from tombstone.ui.theme import ECTOPLASM, GOTHIC_THEME, TOMBSTONE_BANNER


def create_console() -> Console:
    return Console(theme=GOTHIC_THEME)


def render_header(console: Console, target: str) -> None:
    console.print(TOMBSTONE_BANNER)
    console.print(f"[grey62]Consecrated ground:[/grey62] [bold white]{target}[/bold white]")
    console.rule(style="grey35")


KIND_ICON = {
    Kind.FUNCTION: "⚰️  function",
    Kind.METHOD: "⚰️  method",
    Kind.CLASS: "⚰️  class",
    Kind.IMPORT: "👻 import",
    Kind.DEPENDENCY: "🧟 package",
}


def risk_badge(c: Candidate) -> str:
    if c.risk is RiskLevel.SAFE:
        return "[crypt.ghost]SAFE[/crypt.ghost]"
    if c.risk is RiskLevel.ZOMBIE_DEP:
        return "[crypt.zombie]ZOMBIE[/crypt.zombie]"
    return "[crypt.restless]RESTLESS[/crypt.restless]"


def render_summary(console: Console, result: ScanResult) -> None:
    safe = sum(1 for c in result.candidates if c.risk is RiskLevel.SAFE)
    console.print(
        f"[bold white]Necrosis Score:[/bold white] [crypt.zombie]{result.necrosis_score}/100[/crypt.zombie]   "
        f"[crypt.ghost]{safe} ghosts[/crypt.ghost]   "
        f"[crypt.zombie]{result.zombie_count} zombie packages[/crypt.zombie]   "
        f"[crypt.restless]{len(result.elevated)} restless spirits[/crypt.restless]   "
        f"[grey62]{result.dead_lines} dead lines in {result.files_scanned} files[/grey62]"
    )


def render_candidates_table(console: Console, result: ScanResult) -> None:
    if not result.candidates:
        console.print(Panel(
            f"[bold {ECTOPLASM}]The crypt is peaceful. No wandering spirits or zombie packages found.[/bold {ECTOPLASM}]",
            title="Pure Sanctuary", border_style=ECTOPLASM,
        ))
        return
    root = Path(result.root)
    table = Table(
        title="DETECTED CODE SPIRITS & ZOMBIE DEPENDENCIES",
        border_style="grey35", header_style="bold grey85", show_lines=False,
    )
    table.add_column("#", style="dim", justify="right")
    table.add_column("Type")
    table.add_column("Entity", style="bold white", overflow="fold")
    table.add_column("Location", style="grey62", overflow="fold")
    table.add_column("Lines", justify="right")
    table.add_column("Risk")
    for i, c in enumerate(result.candidates, start=1):
        table.add_row(
            str(i), KIND_ICON[c.kind], c.label, c.location(root),
            str(c.lines_count) if c.kind is not Kind.DEPENDENCY else "-", risk_badge(c),
        )
    console.print(table)
    for c in result.elevated:
        console.print(f"  [crypt.restless]![/crypt.restless] [bold white]{c.name}[/bold white] [grey62]{c.reason}[/grey62]")


def epitaph_text(c: Candidate, epitaph: Optional[str] = None) -> str:
    epitaph = epitaph or generate_epitaph(c)
    callers = "0 callers" if c.callers == 0 else f"{c.callers} dead caller(s)"
    safety = {
        RiskLevel.SAFE: "PURE (safe to purge)",
        RiskLevel.ZOMBIE_DEP: "ZOMBIE (never imported)",
        RiskLevel.ELEVATED: "RESTLESS (manual rites required)",
    }[c.risk]
    return (
        f"[bold white]{c.label}[/bold white]\n\n"
        f"[italic #ffd866]\"{epitaph}\"[/italic #ffd866]\n\n"
        f"[#9e9e9e]Blast radius:[/#9e9e9e] {callers}  (score {c.blast_radius:.2f})\n"
        f"[#9e9e9e]Safety rating:[/#9e9e9e] {c.safety_rating}% {safety}\n"
        f"[#9e9e9e]Why:[/#9e9e9e] {c.reason}"
    )


def render_tombstone_card(console: Console, c: Candidate, epitaph: str) -> None:
    console.print(Panel(
        epitaph_text(c, epitaph),
        title="[bold white]R.I.P.[/bold white]", border_style="grey50", expand=False,
    ))

