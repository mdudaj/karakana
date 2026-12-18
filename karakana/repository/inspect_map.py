"""CLI presentation for static project inspection."""

import json
from pathlib import Path

import typer

from .audit import audit


def inspect_map(manifest, as_json, focus=None):
    result = audit(Path.cwd(), manifest, focus)
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    elif result["failures"]:
        for f in result["failures"]:
            typer.echo(f"{f['id']}  {f['location']}  {f['reason']}\nRepair  {f['repair']}\nRerun   {f['rerun']}")
    elif focus is not None:
        for key, value in result.items():
            if key not in ("scope", "failures", "status"):
                typer.echo(f"{key}  {value}")
    else:
        typer.echo(f"{result['project']}  {result['components']} components  {result['modules']} modules  "
                   f"{result['records']} records  static checks passed. Run behavioral tests separately.")
    if result["failures"]:
        raise typer.Exit(1)
