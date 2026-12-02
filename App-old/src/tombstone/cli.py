"""
Tombstone CLI Application.
"""

from pathlib import Path
from typing import Optional
import typer
from rich.prompt import Confirm, Prompt
from rich.progress import Progress, SpinnerColumn, TextColumn

from tombstone.scanner import scan_repository
from tombstone.exorcist import exorcise_candidate
from tombstone.epitaph import generate_epitaph
from tombstone.ui.graveyard_view import (
    create_console,
    render_candidates_table,
    render_header,
    render_tombstone_card,
)

app = typer.Typer(
    name="tombstone",
    help="🪦 Autonomous Dead Code & Ghost Dependency Exorcist powered by Kiro.",
    add_completion=False
)
console = create_console()


@app.command()
def scan(
    target: str = typer.Argument(".", help="Path to repository or directory to scan.")
):
    """Scan target repository for dead functions and zombie packages."""
    target_path = Path(target).resolve()
    render_header(console, str(target_path))

    with Progress(
        SpinnerColumn(spinner_name="dots12", style="spring_green3"),
        TextColumn("[spring_green3]Communing with the codebase AST...[/spring_green3]"),
        console=console,
        transient=True
    ) as progress:
        progress.add_task("scan", total=None)
        candidates = scan_repository(str(target_path))

    render_candidates_table(console, candidates)

    if candidates:
        console.print(
            "\n[bold white]Next rites:[/bold white] Run [bold spring_green3]tombstone exorcise "
            f"{target}[/bold spring_green3] to lay safe spirits to rest.\n"
        )


@app.command()
def exorcise(
    target: str = typer.Argument(".", help="Path to repository or directory to exorcise."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt and proceed immediately."),
    force: bool = typer.Option(False, "--force", "-f", help="Force excision even if reflection risk is detected.")
):
    """Autonomously purge dead code with Kiro verification hooks and auto-resurrection safety."""
    target_path = Path(target).resolve()
    render_header(console, str(target_path))

    candidates = scan_repository(str(target_path))
    if not candidates:
        console.print("[bold spring_green3]✨ No restless spirits found to exorcise.[/bold spring_green3]")
        return

    render_candidates_table(console, candidates)

    # Filter safe vs dynamic
    safe_candidates = [c for c in candidates if c.risk_level != "ELEVATED_DYNAMIC"]
    risky_candidates = [c for c in candidates if c.risk_level == "ELEVATED_DYNAMIC"]

    console.print(
        f"\n[grey85]Found [bold spring_green3]{len(safe_candidates)}[/bold spring_green3] safe candidates "
        f"and [bold orange3]{len(risky_candidates)}[/bold orange3] candidates with dynamic reflection risk.[/grey85]"
    )

    if not yes and not Confirm.ask("Do you wish to proceed with the Exorcism Rites?", default=True):
        console.print("[italic grey50]The spirits remain undisturbed. Fleeing...[/italic grey50]")
        return

    console.print("\n[bold spring_green3]🕯️  COMMENCING SACRED EXORCISM RITES...[/bold spring_green3]\n")

    # Sort candidates by lineno DESCENDING so pruning lines does not alter line numbers above it!
    candidates_sorted = sorted(candidates, key=lambda c: c.lineno, reverse=True)

    for candidate in candidates_sorted:
        with Progress(
            SpinnerColumn(spinner_name="aesthetic", style="spring_green3"),
            TextColumn(f"[grey70]Exorcising [bold white]{candidate.name}[/bold white]...[/grey70]"),
            console=console,
            transient=True
        ) as prog:
            prog.add_task("exorcise", total=None)
            res = exorcise_candidate(candidate, force=force)

        if res.success:
            render_tombstone_card(console, candidate, res.epitaph)
        else:
            console.print(
                f"[bold red]❌ Exorcism Skipped/Halted for {candidate.name}:[/bold red] [grey70]{res.message}[/grey70]"
            )

    console.print("\n[bold spring_green3]✨ Rites completed. Codebase sanctified.[/bold spring_green3]\n")


@app.command()
def cemetery(
    kiro_dir: str = typer.Option(".kiro", help="Path to .kiro directory")
):
    """Inspect the digital cemetery of all past exorcised code."""
    import json
    p = Path(kiro_dir) / "cemetery" / "graveyard.json"
    if not p.exists():
        console.print("[grey50]No spirits have been buried yet. Run 'tombstone exorcise' first.[/grey50]")
        return

    records = json.loads(p.read_text(encoding="utf-8"))
    console.print(f"[bold white]🪦  THE DIGITAL CEMETERY ({len(records)} Spirits at Rest)[/bold white]\n")
    for r in records:
        console.print(f"[spring_green3]• {r['name']}[/spring_green3] [dim]({r['lines_buried']} lines pruned)[/dim]")
        console.print(f"  [italic yellow]\"{r['epitaph']}\"[/italic yellow]\n")


if __name__ == "__main__":
    app()
