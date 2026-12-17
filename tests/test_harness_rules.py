"""Contract and discovery behavior for the Karakana engineering pilot."""

import ast
import json
from pathlib import Path
import subprocess

import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.harness.rules import AUTHORITY, CAPABILITY, CLOCK, DELIVERY, DOWNLOAD, RULES, UPGRADE, VISIBILITY

ROOT = Path(__file__).resolve().parents[1]


def explain(*args):
    result = CliRunner().invoke(app, ["harness", "explain", *args, "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    return report["scope"], [rule["id"] for rule in report["rules"]]


def test_index_and_architecture_are_navigable():
    assert {r.id for r in RULES} == {"readiness-determinism", "release-authority", "release-downloads",
                                      "roster-upgrade", "roster-diagnostics", "capability-preview", "integration-recovery",
                                      "delivery-orchestration"}
    assert len(RULES) == 8
    for guide in ("AGENTS.md", "README.md", "ubongo/projects/karakana/architecture.md"):
        assert "ARCHITECTURE.md" in (ROOT / guide).read_text()
    assert "readiness.evaluate" in (ROOT / "ARCHITECTURE.md").read_text()
    for rule in RULES:
        assert all(vars(rule).values())
        assert len(rule.tests) == len(rule.minimum_cases) and min(rule.minimum_cases) > 0
        assert all((ROOT / name).is_file() for name in rule.paths)
        for selector in rule.tests:
            path, symbol = selector.split("::")
            tree = ast.parse((ROOT / path).read_text())
            assert symbol in {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_discovery_from_path():
    assert explain() == ("all", [r.id for r in RULES])
    assert explain("./" + DELIVERY + "readiness.py") == ("paths", [CLOCK.id, CAPABILITY.id])
    assert explain(DELIVERY + "preview/seal.py") == ("paths", [CAPABILITY.id])
    assert explain(DELIVERY + "continuation.py") == ("paths", ["integration-recovery", "delivery-orchestration"])
    assert explain(DELIVERY + "run.py") == ("paths", ["delivery-orchestration"])
    assert explain("tests/roster_runtime.py") == ("paths", [VISIBILITY.id])
    assert explain("tests/roster_contract.py")[1] == [UPGRADE.id, VISIBILITY.id]
    assert explain(DELIVERY + "preview/roster_v2.py") == ("paths", [UPGRADE.id])
    assert explain(DELIVERY + "preview/runner.py") == ("paths", [AUTHORITY.id, DOWNLOAD.id, UPGRADE.id, VISIBILITY.id, CAPABILITY.id])
    assert explain(DELIVERY + "release/stage.py") == ("paths", [AUTHORITY.id, DOWNLOAD.id])
    for path in ("karakana/campaigns/manifest.py", DELIVERY + "contract.py", "unknown.py"):
        assert explain(path) == ("full-fallback", [r.id for r in RULES])
    text = CliRunner().invoke(app, ["harness", "explain", DELIVERY + "readiness.py"])
    assert 'plan["now"]' in text.stdout and "test_matrix" in text.stdout and "Repair" in text.stdout


@pytest.mark.parametrize("args", [("foo", "--changed"), ("--base", "main"), ("/tmp",), ("../escape",)])
def test_ambiguous_or_external_path(args):
    assert CliRunner().invoke(app, ["harness", "explain", *args]).exit_code == 2


def git(*args):
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def test_git_changes_include_both_names_and_untracked_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    git("init", "-b", "main")
    old = Path(DELIVERY + "readiness.py")
    new = Path(DELIVERY + "release/controller.py")
    new.parent.mkdir(parents=True)
    old.write_text("original")
    git("add", ".")
    git("commit", "-m", "base")
    git("switch", "-c", "task")
    assert explain("--changed")[0] == "all"
    old.write_text("updated")
    assert explain("--changed")[1] == [CLOCK.id, CAPABILITY.id]
    git("add", ".")
    old.write_text("original")
    assert explain("--changed")[1] == [CLOCK.id, CAPABILITY.id]
    git("add", ".")
    old.rename(new)
    assert explain("--changed")[1] == [CLOCK.id, AUTHORITY.id, CAPABILITY.id, "delivery-orchestration"]
    git("add", ".")
    git("commit", "-m", "move")
    assert explain("--changed", "--base", "main")[1] == [CLOCK.id, AUTHORITY.id, CAPABILITY.id, "delivery-orchestration"]
    Path("unknown\nname").touch()
    assert explain("--changed")[0] == "full-fallback"
    assert explain("--changed", "--base", "missing")[0] == "git-unavailable"


def test_ambiguous_or_empty_base_never_narrows_rules(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "base")
    git("switch", "-c", "task")
    controller = Path(DELIVERY + "release/controller.py")
    controller.parent.mkdir(parents=True)
    controller.touch()
    git("add", ".")
    git("commit", "-m", "controller")
    assert explain("--changed", "--base", "")[0] == "git-unavailable"
    git("tag", "main")
    git("config", "core.warnAmbiguousRefs", "false")
    Path(DELIVERY + "readiness.py").touch()
    assert explain("--changed")[0] == "git-unavailable"
    assert explain("--changed", "--base", "main")[0] == "git-unavailable"
    assert explain("--changed", "--base", "refs/heads/main")[1] == [CLOCK.id, AUTHORITY.id, CAPABILITY.id, "delivery-orchestration"]


@pytest.mark.parametrize("command", ["explain", "check"])
def test_changed_from_subdirectory_returns_usage_error(tmp_path, monkeypatch, command):
    monkeypatch.chdir(tmp_path)
    git("init", "-b", "main")
    subdir = tmp_path / "child"
    subdir.mkdir()
    monkeypatch.chdir(subdir)
    result = CliRunner().invoke(app, ["harness", command, "--changed"])
    assert result.exit_code == 2 and "repository root" in result.output
