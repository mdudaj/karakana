"""Discover engineering rules without executing project scripts."""

from dataclasses import asdict
import json
from pathlib import Path
import subprocess

import typer

from ..repository.inspect_map import doctor, quality
from .diagnostics.commands import diagnose, trace
from .rules import select

app = typer.Typer(help="Inspect engineering rules, check for drift and diagnose a roster upgrade.", no_args_is_help=True)
app.command("diagnose")(diagnose)
app.command("trace")(trace)
app.command("quality")(quality)
app.command("doctor")(doctor)


def _git(*args):
    result = subprocess.run(["git", "--no-replace-objects", "-c", "core.warnAmbiguousRefs=true", *args],
                            capture_output=True, check=True, timeout=15)
    # Git can resolve an ambiguous name successfully while warning on stderr.
    if result.stderr:
        raise subprocess.SubprocessError("Cannot narrow scope safely")
    return result.stdout


def _changes(base):
    if not base.strip():
        return None
    try:
        if _git("rev-parse", "--show-prefix").strip():
            raise typer.BadParameter("Run --changed from the repository root.")
        ref = _git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").decode().strip()
        ancestor = _git("merge-base", ref, "HEAD").decode().strip()
        # Disable rename detection to include both sides. Include staged paths
        # even when another edit has restored the working file to its old bytes.
        args = ("diff", "--name-only", "--no-renames", "--no-ext-diff", "-z")
        results = (_git(*args, ancestor, "HEAD", "--"), _git(*args, "--cached", "--"),
                   _git(*args, "--"), _git("ls-files", "--others", "--exclude-standard", "-z"))
        return sorted({p.decode() for result in results for p in result.split(b"\0") if p})
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def selection(path, changed, base):
    if (changed and path is not None) or (base is not None and not changed):
        raise typer.BadParameter("Choose a path or --changed with an optional --base.")
    if path is not None and (path.is_absolute() or ".." in path.parts):
        raise typer.BadParameter("Use a path relative to the repository root.")
    paths = _changes("main" if base is None else base) if changed else ([path.as_posix()] if path else [])
    rules, scope = select(paths)
    if paths is None:
        scope = "git-unavailable"
    return rules, scope


@app.command()
def explain(path: Path | None = typer.Argument(None, help="Repository-relative file."),
            changed: bool = typer.Option(False, "--changed", help="Include committed and local changes."),
            base: str | None = typer.Option(None, "--base", help="Compare against this branch or commit. Default main."),
            manifest: str | None = typer.Option(None, "--map", help="Inspect a project map from its root."),
            as_json: bool = typer.Option(False, "--json")):
    """Show applicable rules and focused tests. No checks are executed."""
    if manifest is not None:
        from ..repository.inspect_map import inspect_map
        if changed or base is not None or path is None:
            raise typer.BadParameter("Use a single file with --map for static project inspection.")
        return inspect_map(manifest, as_json, path.as_posix())
    rules, scope = selection(path, changed, base)
    if as_json:
        typer.echo(json.dumps(dict(scope=scope, rules=[asdict(r) for r in rules]), sort_keys=True))
        return
    typer.echo(f"Engineering guidance  {scope}  ·  {len(rules)} selected")
    if scope in ("git-unavailable", "full-fallback"):
        typer.echo("Could not narrow the change safely. Showing all pilot rules.")
    for rule in rules:
        typer.echo(f"\n{rule.id}  ·  {rule.owner}\n{rule.requirement}\n{rule.reason}")
        typer.echo(f"Example  {rule.example}\nRepair   {rule.repair}")
        typer.echo("Test     python -m pytest -q " + " ".join(rule.tests))


@app.command()
def check(path: Path | None = typer.Argument(None, help="Repository-relative file."),
          changed: bool = typer.Option(False, "--changed", help="Include committed and local changes."),
          base: str | None = typer.Option(None, "--base", help="Compare against this branch or commit. Default main."),
          manifest: str | None = typer.Option(None, "--map", help="Inspect a project map from its root."),
          as_json: bool = typer.Option(False, "--json")):
    """Check engineering rules in the current Karakana development checkout."""
    if manifest is not None:
        from ..repository.inspect_map import inspect_map
        if changed or base is not None or path is not None:
            raise typer.BadParameter("Use only --map for static project inspection.")
        return inspect_map(manifest, as_json)
    from .checks import check as run_checks

    rules, scope = selection(path, changed, base)
    try:
        result = run_checks(Path.cwd(), rules, scope)
    except OSError as exc:
        raise typer.BadParameter("Run from a complete Karakana development checkout.") from exc
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Engineering checks  {result['status']}  ·  {result['passed']} cases passed")
        for failure in result["failures"]:
            typer.echo(f"{failure['id']}  {failure['location']}\n{failure['reason']}")
            typer.echo(f"Repair   {failure['repair']}\nRerun    {failure['rerun']}")
    if result["failures"]:
        raise typer.Exit(1)


@app.command()
def maintain(as_json: bool = typer.Option(False, "--json"),
             manifest: str | None = typer.Option(None, "--map", help="Inspect a project map from its root.")):
    """Find drift in local engineering guidance and checks. Propose repairs without editing."""
    if manifest is not None:
        from ..repository.inspect_map import inspect_map
        return inspect_map(manifest, as_json)
    from typer.main import get_command
    from .maintenance import scan

    try:
        result = scan(Path.cwd(), get_command(app).commands)
    except (OSError, ValueError, RecursionError) as exc:
        raise typer.BadParameter("Use a complete development checkout with the dev dependencies.") from exc
    if as_json:
        typer.echo(json.dumps(result, sort_keys=True))
    else:
        typer.echo(f"Maintenance  {result['status']}  ·  {result['rules']} rules  ·  "
                   f"{result['minimum_cases']} minimum cases")
        if proposal := result["proposal"]:
            typer.echo("Proposed repairs")
            for item in result["findings"]:
                line = f":{item['line']}" if item["line"] else ""
                typer.echo(f"{item['path']}{line}  {item['reason']}\n  {item['repair']}")
            typer.echo("Verify\n  " + "\n  ".join(proposal["verify"]))
            typer.echo(proposal["review"])
    if result["findings"]:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
