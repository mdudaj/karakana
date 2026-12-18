"""Exercise packaged CLI resources without reading or writing a real project."""

import json
from pathlib import Path
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from karakana.cli import app


def cli(*args, code=0):
    result = CliRunner().invoke(app, [*map(str, args), "--json"])
    assert result.exit_code == code, (result.output, result.exception)
    return result.output if code else json.loads(result.output)


def snapshot(path):
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def test_project_draft(tmp_path):
    root = tmp_path / "starter"
    args = ("project", "init", root, "--name", "Clinic", "--owner", "Intake team")
    prospect = cli(*args)
    assert not root.exists() and prospect["status"] == "preview"
    result = cli(*args, "--write")
    assert result == dict(prospect, status="created") and sorted(snapshot(root)) == result["files"]
    mapping = result["maps"]["repository.json"]
    assert all((root / p).is_file() for p in mapping["components"] + mapping["records"])
    assert mapping["project"] == "Clinic" and "{{" in (root / "AGENTS.md").read_text()
    assert "docs/components/core/component.json" in result["maps"]
    before = snapshot(root)
    cli(*args, "--write", code=2)
    assert snapshot(root) == before


def test_runnable_example(tmp_path):
    root = tmp_path / "parcel"
    result = cli("project", "init", root, "--example", "--write")
    assert result["maps"]["repository.json"]["project"] == "Parcel desk"
    subprocess.run([sys.executable, "-IB", "tests/test_shipping.py"], cwd=root, timeout=15, check=True)


def test_existing_layout_and_component(tmp_path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib/b.py").write_text("raise AssertionError('never execute')")
    (tmp_path / "lib/a.py").touch()
    for name in ("test.py", "guide.md", "AGENTS.md", "repository.json"):
        (tmp_path / name).write_text("untouched")
    before = snapshot(tmp_path)
    args = ("project", "adopt", tmp_path, "--name", "Clinic", "--owner", "Team", "--component", "intake",
            "--source-root", "lib", "--test", "test.py", "--record", "guide.md")
    preview = cli(*args)
    assert snapshot(tmp_path) == before
    assert cli(*args, "--write") == dict(preview, status="created")
    policy = preview["maps"]["karakana-adoption/component.json"]
    assert policy["modules"] == {"a.py": "unclassified", "b.py": "unclassified"}
    assert policy["tests"] == ["test.py"] and not policy["public"] and not policy["allow"]
    assert all(k.startswith("karakana-adoption/") for k in preview["files"])
    cli(*args, "--write", code=2)
    component = ("component", "init", "outbox", "--root", tmp_path, "--owner", "Team")
    draft = cli(*component)
    assert not (tmp_path / "docs").exists()
    assert cli(*component, "--write") == dict(draft, status="created")
    cli(*component, "--write", code=2)
    assert before.items() <= snapshot(tmp_path).items()


@pytest.mark.parametrize("invalid", ["../peer", "/absolute", "foo/bar", "bad-key", "..", " ", "bad\nheading"])
def test_no_path_injection(tmp_path, invalid):
    cli("component", "init", invalid, "--root", tmp_path, "--owner", "Team", "--write", code=2)
    assert not list(tmp_path.iterdir())


def test_linked_destination_and_input(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    sibling = tmp_path / "other"
    sibling.mkdir()
    (root / "docs").symlink_to(sibling)
    cli("component", "init", "demo", "--owner", "Team", "--root", root, "--write", code=2)
    (root / "lib").mkdir()
    (root / "lib/module.py").symlink_to(sibling / "absent")
    cli("project", "adopt", root, "--name", "Demo", "--owner", "Team", "--component", "demo",
        "--source-root", "lib", "--write", code=2)
    assert not list(sibling.iterdir()) and not (root / "karakana-adoption").exists()
