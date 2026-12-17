"""One foreground delivery. Send live assignments to the trusted host on stderr."""

import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import typer

from .continuation import supervise
from .inputs import load_input
from .orchestration import inspect
from .preview.runner import PreviewError


def watch_outcome(root, path, approval, seconds, notify):
    deadline = time.monotonic() + seconds
    sent = set()
    while True:
        result = supervise(root, "outcome", path=path, approval=approval)
        review = result.get("independent") or {}
        if result["status"] == "delegate":
            key = (review["request"], len(review["attempts"]))
            if key not in sent:
                notify(dict(event="delegate", run=result["run"], independent=review))
                sent.add(key)
        remaining = deadline - time.monotonic()
        if remaining <= 0 or result["status"] not in ("delegate", "reviewing", "waiting"):
            return result
        time.sleep(min(5, remaining))
        if time.monotonic() >= deadline:
            return result


def run(plan: Path, apply: str | None = typer.Option(None, "--apply", help="Approved outcome digest."),
        watch: int = typer.Option(300, "--watch", min=0, max=3600, help="Seconds to poll. Zero runs one pass."),
        as_json: bool = typer.Option(False, "--json")):
    """Inspect locally or continue an approved outcome to its mode boundary."""
    def notify(event):
        print(json.dumps(event, sort_keys=True), file=sys.stderr, flush=True)

    try:
        root = Path.cwd()
        if apply is None:
            result = inspect(root, load_input(plan))
        else:
            result = watch_outcome(root, plan, apply, watch, notify)
    except (ValueError, OSError, KeyError, TypeError, sqlite3.Error, RecursionError,
            PreviewError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, (ValueError, PreviewError)) else "Inspect plan and journal."
        typer.echo(f"Delivery held. {reason}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(json.dumps(result, sort_keys=True, indent=None if as_json else 2))
    if result["status"] not in ("local", "complete", "qualified"):
        raise typer.Exit(3)
