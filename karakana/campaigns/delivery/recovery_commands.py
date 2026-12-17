"""Explicit local journal commands. No provider or campaign execution adapters."""

import json
from pathlib import Path
import sqlite3

import typer

from .inputs import load_input
from .recovery import Journal

app = typer.Typer(help="Persist and resume local delivery projections.", no_args_is_help=True)


def _call(method, *args, **kwargs):
    try:
        journal = Journal(Path.cwd())
        result = getattr(journal, method)(*args, **kwargs)
        typer.echo(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, sqlite3.Error, RecursionError) as error:
        typer.echo(f"Recovery error: {error}", err=True)
        raise typer.Exit(2) from error


def _input(path):
    try:
        return load_input(path)
    except (ValueError, OSError, RecursionError) as error:
        typer.echo(f"Invalid recovery input: {error}", err=True)
        raise typer.Exit(2) from error


@app.command()
def start(snapshot: Path, reviewer: str | None = typer.Option(None, "--reviewer")):
    """Start once from a current snapshot. Optionally pin a permitted technical reviewer."""
    _call("start", _input(snapshot), reviewer=reviewer)


@app.command()
def resume(run: str):
    """Expire abandoned leases, recheck readiness and show the current queue."""
    _call("resume", run)


@app.command()
def wait(run: str, seconds: int = typer.Option(30, "--seconds")):
    """Wait locally for a changed decision, evidence, expiry or bounded timeout."""
    _call("wait", run, seconds)


@app.command()
def history(run: str):
    """Show the private transition history of one outcome."""
    _call("history", run)


@app.command()
def observe(run: str, observation: Path):
    """Ingest one uniquely identified check or review and recompute eligibility."""
    _call("observe", run, _input(observation))


@app.command()
def control(run: str, generation: int, change: Path):
    """Update controls at an expected generation. Existing grants may only narrow."""
    _call("control", run, generation, _input(change))


@app.command()
def claim(run: str, worker: str, lease: int = typer.Option(60, "--lease")):
    """Reserve the next eligible operation for 1–3600 seconds."""
    _call("claim", run, worker, lease=lease)


@app.command()
def begin(run: str, attempt: str):
    """Recheck eligibility and persist intent. Never dispatch a worker or remote effect."""
    _call("begin", run, attempt)


@app.command()
def finish(run: str, attempt: str, source: str):
    """Record an owned operation's confirmed receipt before the lease ends."""
    _call("finish", run, attempt, source)


@app.command()
def reconcile(run: str, attempt: str, resolution: str, source: str):
    """Record a separate lookup result of confirmed, absent or unknown."""
    _call("reconcile", run, attempt, resolution, source)
