"""Karakana's local-only roster Preview."""

from pathlib import Path
import json
import sqlite3
import subprocess
import typer

from . import runner
from .controller import run_preview


def preview(strategy: str = typer.Option("adaptive", "--strategy"),
            serve: bool = typer.Option(False, "--serve"),
            team_summary: bool = typer.Option(False, "--team-summary", help="Show people by team with --serve."),
            learning: bool = typer.Option(False, "--learning"),
            as_json: bool = typer.Option(False, "--json")):
    """Verify a disposable roster app or open an interactive local session."""
    try:
        if team_summary and not serve:
            raise ValueError("Use --team-summary with --serve")
        if serve:
            if learning or as_json or strategy != "adaptive":
                raise ValueError("Use --serve without learning, JSON or a strategy")
            with runner.interactive(team_summary=team_summary) as ports:
                typer.echo("Disposable roster · sample data only · Ctrl+C to close")
                for role, port in ports.items():
                    typer.echo(f"{role.title()}  http://127.0.0.1:{port}/")
                try:
                    runner.wait_for_exit(ports)
                except KeyboardInterrupt:
                    return
            return
        report = run_preview(Path.cwd(), strategy, learning)
        if as_json:
            typer.echo(json.dumps(report, sort_keys=True))
            return
        typer.echo(f"Roster Preview passed · {strategy} · {report['parallelism']} concurrent trial(s)")
        for name, trial in report["trials"].items():
            typer.echo(f"{name}  invalid {trial['invalid']}   saved {trial['corrected']}   "
                       f"restart {trial['restart']}   retry {trial['retry']}   audit {trial['audit']}")
        typer.echo("Viewer and reviewer writes denied. Reviewer verified all 11 records.")
        typer.echo(f"Context characters  {report['context']}   Learning  {report['learning']}")
        typer.echo(f"Inspect with karakana delivery recovery resume {report['run']}")
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, runner.PreviewError) as exc:
        typer.echo(f"Preview failed: {exc}", err=True)
        raise typer.Exit(1) from exc
