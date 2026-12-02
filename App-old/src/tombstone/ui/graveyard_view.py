"""
Interactive Gothic Terminal Views rendered with Rich.
"""

from typing import List
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.layout import Layout

from tombstone.scanner import DeadNodeCandidate
from tombstone.ui.theme import GOTHIC_THEME, TOMBSTONE_BANNER, SKULL_ART


def create_console() -> Console:
    return Console(theme=GOTHIC_THEME)


def render_header(console: Console, target_dir: str):
    console.print(TOMBSTONE_BANNER)
    console.print(f"[grey62]🕯️  Consecrated Ground:[/grey62] [bold white]{target_dir}[/bold white]")
    console.print("―" * 78, style="grey35")


def render_candidates_table(console: Console, candidates: List[DeadNodeCandidate]):
    if not candidates:
        console.print(Panel(
            "[bold spring_green3]✨ The crypt is peaceful. No wandering code spirits or ghost packages detected![/bold spring_green3]",
            title="[bold green]Pure Sanctuary[/bold green]",
            border_style="spring_green3"
        ))
        return

    table = Table(
        title="💀 DETECTED CODE SPIRITS & ZOMBIE DEPENDENCIES",
        border_style="grey35",
        header_style="bold grey85",
        show_lines=True
    )

    table.add_column("#", style="dim", width=4, justify="center")
    table.add_column("Type", width=12)
    table.add_column("Entity / Function", style="bold white", width=30)
    table.add_column("Lines", justify="right", width=7)
    table.add_column("Risk Assessment", width=22)

    for idx, c in enumerate(candidates, start=1):
        if c.risk_level == "SAFE":
            risk_badge = "[bold spring_green3]🛡️ SAFE (0 Callers)[/bold spring_green3]"
        elif c.risk_level == "ZOMBIE_DEP":
            risk_badge = "[bold red]🧟 ZOMBIE PKG[/bold red]"
        else:
            risk_badge = "[bold orange3]⚠️ DYNAMIC REFLECTION[/bold orange3]"

        type_badge = "⚰️  Function" if c.node_type == "function" else "📦 Dependency"
        table.add_row(
            str(idx),
            type_badge,
            c.name,
            str(c.lines_count),
            risk_badge
        )

    console.print(table)


def render_tombstone_card(console: Console, candidate: DeadNodeCandidate, epitaph: str):
    content = f"""
[grey70]Entity:[/grey70] [bold white]{candidate.name}[/bold white]
[grey70]Location:[/grey70] [dim]{candidate.file_path}:{candidate.lineno}[/dim]
[grey70]Status:[/grey70] [spring_green3]Safely Laid to Rest ({candidate.lines_count} lines pruned)[/spring_green3]

[italic yellow]"{epitaph}"[/italic yellow]
"""
    console.print(Panel(
        content.strip(),
        title="[bold white]🪦 DIGITAL TOMBSTONE 🪦[/bold white]",
        border_style="grey50",
        expand=False
    ))
