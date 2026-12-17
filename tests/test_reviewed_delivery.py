"""Cross-command regressions for the Karakana harness review."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest
from typer.testing import CliRunner

from karakana.cli import app
from karakana.codex.patch import PatchCapture
from karakana.codex.reviewer import PatchReviewer
from karakana.patch.apply import apply_patch_run
from karakana.patch.branch import create_patch_branch
from karakana.patch.commit import commit_patch_run
from karakana.patch.gates import run_patch_gate
from karakana.skillpacks.resolver import SkillpackResolver
from karakana.traces.store import TraceStore
from tests.test_handoff_provenance import make_trace


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, text=True, capture_output=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-b", "work")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    (tmp_path / ".gitignore").write_text(".karakana/\n")
    (tmp_path / "note.md").write_text("before\n")
    (tmp_path / "other.md").write_text("unrelated\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "base")
    return tmp_path


def review(repo, **kwargs):
    patch = PatchCapture(repo).capture_diff(**kwargs)
    PatchReviewer(repo).review_diff(Path(patch.diff_path))
    return patch.patch_run_id


def test_exact_commit_dry_run_and_untracked_file(repo):
    (repo / "note.md").write_text("after\n")
    (repo / "new.md").write_text("unreviewed\n")
    run = review(repo)
    assert run_patch_gate(repo, run)[0].risk_level == "low"
    index = repo / ".git/index"
    before = index.read_bytes()
    assert commit_patch_run(repo, run, "docs", stage=True).status == "dry_run"
    assert index.read_bytes() == before
    assert commit_patch_run(repo, run, "docs", stage=True, write=True).committed
    assert git(repo, "show", "--format=", "--name-only", "HEAD") == "note.md"
    assert git(repo, "status", "--short") == "?? new.md"
    assert not commit_patch_run(repo, review(repo), "empty", stage=True, write=True).committed


@pytest.mark.parametrize("change", ["unrelated", "edited", "partial", "base", "diff", "blocked"])
def test_rejects_drift_without_touching_index(repo, change):
    (repo / "note.md").write_text("after\n")
    run = review(repo)
    if change == "unrelated":
        (repo / "other.md").write_text("different\n")
        git(repo, "add", "other.md")
    elif change in ("partial", "edited"):
        (repo / "note.md").write_text("later edit\n")
        if change == "partial":
            git(repo, "add", "note.md")
            (repo / "note.md").write_text("after\n")
    elif change == "base":
        git(repo, "commit", "--allow-empty", "-m", "new head")
    elif change == "diff":
        path = repo / ".karakana/patches" / run / "changes.diff"
        path.write_text(path.read_text().replace("+after", "+other"))
        assert apply_patch_run(repo, run, write=True).status == "blocked"
    else:
        (repo / "note.md").write_text("OpenSearch query\n")
        run = review(repo)
        assert "opensearch_index" in run_patch_gate(repo, run)[0].metadata["high_risk_signals"]
    head = git(repo, "rev-parse", "HEAD")
    index = repo / ".git/index"
    before = index.read_bytes()
    assert commit_patch_run(repo, run, "docs", stage=True, write=True).status == "blocked"
    assert index.read_bytes() == before
    assert git(repo, "rev-parse", "HEAD") == head


def test_apply_and_commit_only_captured_changes(repo):
    (repo / "note.md").write_text("after\n")
    run = review(repo)
    git(repo, "restore", "note.md")
    assert apply_patch_run(repo, run, write=True, stage=True).applied
    assert git(repo, "diff", "--cached", "--name-only") == "note.md"
    assert commit_patch_run(repo, run, "docs", write=True).committed
    (repo / "new.md").write_text("new\n")
    git(repo, "add", "new.md")
    assert commit_patch_run(repo, review(repo, include_staged=True), "new", write=True).committed


@pytest.mark.parametrize("binding", ["capture", "gate", "project"])
def test_writes_retain_skillpack_blocks(repo, binding):
    (repo / "skillpacks").mkdir()
    shutil.copyfile("skillpacks/karakana.yml", repo / "skillpacks/karakana.yml")
    (repo / "secrets").mkdir()
    fixture = repo / "secrets/dummy.md"
    fixture.write_text("fixture\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "fixture")
    fixture.write_text("after\n")
    run = review(repo, skillpack="karakana" if binding == "capture" else None,
                 project="karakana" if binding == "project" else None)
    context = SkillpackResolver(repo).resolve_for_project("karakana") if binding == "gate" else None
    assert "skillpack_blocked_path" in run_patch_gate(repo, run, context)[0].metadata["blocking_signals"]
    assert commit_patch_run(repo, run, "fixture", stage=True, write=True, allow_high_risk=True).status == "blocked"
    git(repo, "restore", "secrets/dummy.md")
    assert apply_patch_run(repo, run, write=True, allow_high_risk=True).status == "blocked"
    assert fixture.read_text() == "fixture\n"


@pytest.mark.parametrize("case", ["absent", "missing", "foreign", "classification", "incomplete", "valid"])
def test_strict_protocol_requires_exact_project_task(repo, monkeypatch, case):
    monkeypatch.chdir(repo)
    trace = make_trace(repo, project="other" if case == "foreign" else "demo",
                       command="protocol classify" if case == "classification" else "protocol start",
                       required=["requirements_note"] if case == "incomplete" else ["trace"])
    make_trace(repo)  # A passing unrelated trace must never substitute for this task.
    source = {"absent": None, "missing": "missing"}.get(case, trace.run_id)
    (repo / "note.md").write_text("after\n")
    run = review(repo, project="demo", source_task=source)
    result = CliRunner().invoke(app, ["patch", "gate", "--patch-run", run, "--require-protocol-pass"])
    assert result.exit_code == (0 if case == "valid" else 1), result.output
    receipt = json.loads(next((repo / ".karakana/patch-gates").glob("*/gate.json")).read_text())
    assert receipt["blocked"] == (case != "valid")
    assert TraceStore(repo).latest().status == ("success" if case == "valid" else "failed")


def test_branch_uses_base_and_reports_switch_errors(repo, monkeypatch):
    git(repo, "branch", "base")
    git(repo, "commit", "--allow-empty", "-m", "ahead")
    assert create_patch_branch(repo, "one", "base", "next").can_create
    assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "base")
    assert create_patch_branch(repo, "one", name="work", reuse=True).can_create
    assert git(repo, "branch", "--show-current") == "work"
    monkeypatch.chdir(repo)
    result = CliRunner().invoke(app, ["patch", "branch", "--patch-run", "one", "--create",
                                     "--base", "base", "--name", "bad name"])
    assert result.exit_code == 1 and "Branch was not created." in result.output
    assert git(repo, "branch", "--show-current") == "work"


def test_explicit_combined_capture_and_manifest_binding(repo):
    (repo / "other.md").write_text("staged\n")
    git(repo, "add", "other.md")
    (repo / "note.md").write_text("unstaged\n")
    run = review(repo, include_staged=True)
    assert commit_patch_run(repo, run, "combined", stage=True, write=True).committed
    assert git(repo, "show", "--format=", "--name-only", "HEAD").splitlines() == ["note.md", "other.md"]
    (repo / "other.md").write_text("again\n")
    run = review(repo)
    manifest = repo / ".karakana/patches" / run / "patch.json"
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "project": "different"}))
    assert commit_patch_run(repo, run, "changed", stage=True, write=True).status == "blocked"


def test_commit_failure_preserves_index(repo):
    (repo / "note.md").write_text("after\n")
    run = review(repo)
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    index = repo / ".git/index"
    before = index.read_bytes()
    assert commit_patch_run(repo, run, "declined", stage=True, write=True).status == "error"
    assert before == index.read_bytes()
    assert not (repo / ".git/index.lock").exists()


@pytest.mark.parametrize("command", ["apply", "commit"])
def test_blocked_cli_write_returns_failure(repo, monkeypatch, command):
    monkeypatch.chdir(repo)
    run = review(repo)
    extra = ["--message", "empty"] if command == "commit" else []
    result = CliRunner().invoke(app, ["patch", command, "--patch-run", run, "--write", *extra])
    assert result.exit_code == 1 and "Status: blocked" in result.output
    assert TraceStore(repo).latest().status == "failed"
