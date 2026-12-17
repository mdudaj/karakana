"""Local inspection by default. Only an explicitly pinned plan may request a squash."""

import json
from pathlib import Path
import sqlite3
import subprocess

import typer

from ..continuation import supervise
from ..inputs import load_input
from ..preview.runner import PreviewError
from ..pull_request.github import Unavailable
from .controller import integrate


def integration(plan: Path, apply: str | None = typer.Option(None, "--apply", help="Authorized plan digest."),
                watch: int = typer.Option(0, "--watch", min=0, max=3600),
                as_json: bool = typer.Option(False, "--json")):
    """Inspect or integrate an approved sequence of Karakana roster PRs."""
    try:
        if apply is not None:
            result = supervise(Path.cwd(), "integrate", path=plan, approval=apply, watch=watch)
        else:
            result = integrate(Path.cwd(), load_input(plan), watch=watch)
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, RecursionError,
            PreviewError, Unavailable, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, (ValueError, PreviewError, Unavailable)) else "Inspect plan and journal."
        typer.echo(f"Integration held. {reason}", err=True)
        raise typer.Exit(2) from exc
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Integration  {result['status']}")
        for key, value in result.items():
            if key != "status":
                typer.echo(f"{key}  {value}")
    if result["status"] not in ("local", "complete"):
        raise typer.Exit(3)
