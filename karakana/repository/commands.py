"""Explicit project creation, adoption and component entry points."""

from pathlib import Path

import typer

from .files import encode
from .scaffold import generate


project = typer.Typer(help="Preview or create project records.", no_args_is_help=True)
component = typer.Typer(help="Prepare a component contract.", no_args_is_help=True)


def _run(root, operation, write, as_json, **options):
    try:
        result = generate(root, operation, write, **options)
    except (OSError, ValueError, RuntimeError) as error:
        reason = str(error) if isinstance(error, ValueError) else "Check paths, permissions and any partial output."
        typer.echo(f"Cannot prepare records. {reason}", err=True)
        raise typer.Exit(2) from error
    if as_json:
        typer.echo(encode(result), nl=False)
    else:
        typer.echo(result["status"] + "\n" + "\n".join(result["files"]))
        if operation == "adopt":
            typer.echo(encode(result["maps"]), nl=False)
        typer.echo(result["next_step"])


@project.command()
def init(root: Path, name: str | None = None, owner: str | None = None,
         key: str | None = typer.Option(None, "--component"), example: bool = typer.Option(False, "--example"),
         write: bool = typer.Option(False, "--write"), as_json: bool = typer.Option(False, "--json")):
    """Prepare a draft for an empty directory or a runnable parcel example."""
    _run(root, "init", write, as_json, name=name, owner=owner, key=key, example=example)


@project.command()
def adopt(root: Path, name: str = typer.Option(...), owner: str = typer.Option(...),
          key: str = typer.Option(..., "--component"), source: str = typer.Option(..., "--source-root"),
          records: list[str] = typer.Option([], "--record"), tests: list[str] = typer.Option([], "--test"),
          write: bool = typer.Option(False, "--write"), as_json: bool = typer.Option(False, "--json")):
    """Inventory a Python root. Write only a separate draft when explicitly requested."""
    _run(root, "adopt", write, as_json, name=name, owner=owner, key=key, source=source, records=records, tests=tests)


@component.command("init")
def new_component(key: str, owner: str = typer.Option(...), root: Path = Path("."),
                  write: bool = typer.Option(False, "--write"), as_json: bool = typer.Option(False, "--json")):
    """Prepare component files for review and registration."""
    _run(root, "component", write, as_json, key=key, owner=owner)
