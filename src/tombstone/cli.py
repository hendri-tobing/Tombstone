"""Tombstone command line interface."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm
from rich.syntax import Syntax

from tombstone.cemetery import Cemetery
from tombstone.exorcist import exorcise as run_exorcism
from tombstone.exorcist import find_kiro_dir
from tombstone.models import RiskLevel
from tombstone.scanner import scan_repository
from tombstone.scanner.files import project_root
from tombstone.ui.graveyard_view import (
    create_console,
    render_candidates_table,
    render_header,
    render_summary,
    render_tombstone_card,
)

app = typer.Typer(
    name="tombstone",
    help="Dead code & ghost dependency exorcist, guarded by Kiro specs, steering and hooks.",
    add_completion=False,
    no_args_is_help=True,
)
console = create_console()

CHANNEL_STYLE = {
    "hook": "[bold #00ff66][Hook][/bold #00ff66]",
    "spec": "[bold #00ff66][Spec][/bold #00ff66]",
    "steering": "[bold #ffaa33][Steering][/bold #ffaa33]",
    "error": "[bold #ff3333][Haunted][/bold #ff3333]",
    "info": "[grey62][Crypt][/grey62]",
}


def _scan(target: str):
    try:
        with Progress(
            SpinnerColumn(style="#00ff66"),
            TextColumn("[#00ff66]Communing with the codebase...[/#00ff66]"),
            console=console, transient=True,
        ) as progress:
            progress.add_task("scan", total=None)
            return scan_repository(target)
    except FileNotFoundError as exc:
        console.print(f"[crypt.zombie]{exc}[/crypt.zombie]")
        raise typer.Exit(2)


@app.command()
def scan(
    target: str = typer.Argument(".", help="Repository or file to scan."),
    fail_on_safe: bool = typer.Option(
        False, "--fail-on-safe", help="Exit with code 1 when removable code is found (for CI)."
    ),
) -> None:
    """Scan for dead functions, ghost imports and zombie packages."""
    render_header(console, str(Path(target).resolve()))
    result = _scan(target)
    render_candidates_table(console, result)
    if result.candidates:
        render_summary(console, result)
        console.print(f"\n[bold white]Next rites:[/bold white] [#00ff66]tombstone exorcise {target}[/#00ff66]\n")
    if fail_on_safe and any(c.risk is not RiskLevel.ELEVATED for c in result.candidates):
        raise typer.Exit(1)


@app.command()
def exorcise(
    target: str = typer.Argument(".", help="Repository to exorcise."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation prompt."),
    force: bool = typer.Option(False, "--force", "-f", help="Also attempt restless (dynamic) spirits. Tests still guard the build."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show the diff without touching any file."),
) -> None:
    """Bury dead code, verified by Kiro pre/post hooks, with auto-resurrection."""
    render_header(console, str(Path(target).resolve()))
    result = _scan(target)
    render_candidates_table(console, result)
    if not result.candidates:
        return
    render_summary(console, result)

    ready = [c for c in result.candidates if force or c.risk is not RiskLevel.ELEVATED]
    if not dry_run and ready and not yes and not Confirm.ask(
        f"\nLay {len(ready)} spirit(s) to rest?", default=True, console=console
    ):
        console.print("[italic grey50]The spirits remain undisturbed.[/italic grey50]")
        return

    def on_event(channel: str, message: str) -> None:
        console.print(f"{CHANNEL_STYLE.get(channel, '')} {message}", highlight=False)

    console.print("\n[bold #00ff66]Commencing the exorcism rites...[/bold #00ff66]\n")
    report = run_exorcism(target, result.candidates, force=force, dry_run=dry_run, on_event=on_event)

    if dry_run:
        for path, diff in report.diffs.items():
            console.print(Syntax(diff, "diff", theme="ansi_dark"))
        return
    for c in report.buried:
        render_tombstone_card(console, c, report.epitaphs.get(c.key, ""))
    for c, _why in report.resurrected:
        console.print(f"[crypt.zombie]The ghost fought back![/crypt.zombie] {c.name} was preserved to protect the build.")
    if report.baseline_failed or report.aborted_reason:
        raise typer.Exit(1)
    console.print(
        f"\n[bold #00ff66]Rites complete.[/bold #00ff66] {len(report.buried)} buried, "
        f"{report.lines_buried} lines laid to rest, {len(report.resurrected)} resurrected, "
        f"{len(report.blocked)} restless spirits left untouched.\n"
    )


@app.command()
def cemetery(
    target: str = typer.Argument(".", help="Repository whose cemetery to visit."),
) -> None:
    """Visit the digital cemetery of everything buried so far."""
    root, _ = project_root(target)
    yard = Cemetery(find_kiro_dir(root))
    records = yard.load()
    if not records:
        console.print("[grey50]No spirits have been buried yet. Run 'tombstone exorcise' first.[/grey50]")
        return
    stats = yard.stats()
    console.print(
        f"[bold white]THE DIGITAL CEMETERY[/bold white]  "
        f"[#00ff66]{stats['spirits']} spirits at rest[/#00ff66]  [grey62]{stats['lines']} lines buried[/grey62]\n"
    )
    for r in records:
        console.print(f"[#00ff66]{r['name']}[/#00ff66] [grey62]({r.get('kind', '?')}, {r.get('lines_buried', 0)} lines)[/grey62]")
        console.print(f"  [crypt.epitaph]\"{r['epitaph']}\"[/crypt.epitaph]\n")


@app.command()
def ui(
    target: str = typer.Argument(".", help="Repository to inspect."),
    force: bool = typer.Option(False, "--force", "-f", help="Allow exorcising restless spirits."),
) -> None:
    """Open the interactive gothic TUI."""
    from tombstone.ui.app import TombstoneApp

    TombstoneApp(target, force=force).run()


if __name__ == "__main__":
    app()
