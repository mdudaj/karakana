"""Inspect by default. Only a pinned local rehearsal can run."""

import json
from pathlib import Path
import sqlite3
import subprocess

import typer

from ...manifest import digest
from ..inputs import load_input
from .controller import release


def release_command(plan: Path, apply: str | None = typer.Option(None, "--apply", help="Approved exercise digest."),
                    as_json: bool = typer.Option(False, "--json")):
    """Inspect or qualify a verified roster build on disposable loopback only."""
    try:
        data = load_input(plan)
        original = digest(data)

        def current():
            try:
                return digest(load_input(plan)) == original
            except (OSError, ValueError, RecursionError):
                return False

        result = release(Path.cwd(), data, apply=apply, guard=current)
    except (OSError, sqlite3.Error, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            RecursionError, IndexError) as exc:
        reason = str(exc) if type(exc) is ValueError else "Check the plan, Git objects and private journal."
        typer.echo(f"Release held. {reason}", err=True)
        raise typer.Exit(2) from exc
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Disposable roster  {result['status']}")
        for key, value in result.items():
            if key != "status":
                typer.echo(f"{key}  {value}")
    if result["status"] == "stopped":
        raise typer.Exit(3)
