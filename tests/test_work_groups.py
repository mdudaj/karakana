import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from karakana.campaigns.completions import WorkGroupStore
from karakana.cli import app
from karakana.handoffs.builder import create_handoff
from karakana.handoffs.store import HandoffStore
from tests.test_session_handoff import write_project_context


def group(project="demo", *, title="Review pagination"):
    return {
        "project": project, "id": "page-design", "title": title, "mode": "research",
        "checklist": {"source": "Reviewed page two evidence", "roles": "Verified role-specific actions"},
    }


def artifact(root: Path):
    file = root / "verification.md"
    file.write_text("Checked both roles and followed page two.", encoding="utf-8")
    return {"source": str(file), "roles": str(file)}


def test_issue_and_complete_once_after_exact_checklist_review(tmp_path):
    store = WorkGroupStore(tmp_path)
    store.issue([group()])
    store.issue([group()])
    with pytest.raises(ValueError, match="different checklist"):
        store.issue([group(title="Something else")])
    files = artifact(tmp_path)
    with pytest.raises(ValueError, match="lead must review"):
        store.complete("demo", "page-design", files, reviewed=False)
    with pytest.raises(ValueError, match="exactly"):
        store.complete("demo", "page-design", {"roles": files["roles"]}, reviewed=True)
    with pytest.raises(ValueError, match="existing"):
        store.complete("demo", "page-design", {**files, "source": "missing.md"}, reviewed=True)
    assert store.list(completed_only=True) == []
    completed = store.complete("demo", "page-design", files, reviewed=True)
    assert completed["completed_at"]
    assert len(completed["evidence"]["source"]["sha256"]) == 64
    assert WorkGroupStore(tmp_path).complete("demo", "page-design", files, reviewed=True) == completed
    Path(files["source"]).write_text("Changed after review.", encoding="utf-8")
    with pytest.raises(ValueError, match="different evidence"):
        store.complete("demo", "page-design", files, reviewed=True)
    assert WorkGroupStore(tmp_path).list("demo", completed_only=True) == [completed]


def test_completion_updates_current_handoffs_and_keeps_windows_snapshot(tmp_path, monkeypatch):
    write_project_context(tmp_path)
    write_project_context(tmp_path, "other")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    handoffs = HandoffStore(tmp_path)
    old = create_handoff(tmp_path, "demo")
    old_markdown, _ = handoffs.save(old)
    groups = WorkGroupStore(tmp_path)
    groups.issue([group(), group("other", title="Separate project work")])
    assert "Completed work groups" in old_markdown.read_text(encoding="utf-8")
    assert "Review pagination" not in old_markdown.read_text(encoding="utf-8")
    groups.complete("demo", "page-design", artifact(tmp_path), reviewed=True)
    groups.complete("other", "page-design", artifact(tmp_path), reviewed=True)
    assert len(groups.list("demo", completed_only=True)) == 1
    assert len(groups.list("other", completed_only=True)) == 1

    for command in (["load", "--no-okf-context"], ["show"], ["show", "--full"]):
        result = runner.invoke(app, ["handoff", *command, "--project", "demo"])
        assert result.exit_code == 0, result.output
        assert "page-design" in result.output and "completed" in result.output
        assert "Review pagination" not in result.output
        assert "Verified role-specific actions" not in result.output
        assert "Separate project work" not in result.output
    assert not handoffs.load(old.handoff_id).completion_notices
    assert "Review pagination" not in old_markdown.read_text(encoding="utf-8")

    new_markdown, _ = handoffs.save(create_handoff(tmp_path, "demo"))
    assert "page-design" in new_markdown.read_text(encoding="utf-8")
    assert "Review pagination" not in new_markdown.read_text(encoding="utf-8")
    assert "Verified role-specific actions" not in new_markdown.read_text(encoding="utf-8")
    # Emulate transfer to another machine using the portable handoff only.
    groups.path.unlink()
    assert handoffs.latest("demo").completion_notices
    portable = create_handoff(tmp_path, "demo")
    assert portable.completion_notices
    assert not any(notice["project"] != "demo" for notice in portable.completion_notices)


def test_cli_hides_pending_and_does_not_import_simulator_events(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    manifest = tmp_path / "groups.json"
    manifest.write_text(json.dumps([group()]), encoding="utf-8")
    verification = tmp_path / "receipt.json"
    verification.write_text(json.dumps(artifact(tmp_path)), encoding="utf-8")
    assert runner.invoke(app, ["campaign", "issue", str(manifest)]).exit_code == 0
    assert runner.invoke(app, ["campaign", "notices"]).exit_code != 0
    assert json.loads(runner.invoke(app, ["campaign", "notices", "--project", "demo"]).output) == {"groups": []}
    assert "page-design" in runner.invoke(app, ["campaign", "notices", "--project", "demo", "--all"]).output
    complete = ["campaign", "complete", "page-design", str(verification), "--project", "demo"]
    assert runner.invoke(app, complete).exit_code == 1
    result = runner.invoke(app, complete + ["--reviewed"])
    assert result.exit_code == 0
    assert set(json.loads(result.output)) == {"project", "id", "mode", "completed_at", "state"}
    ordinary = runner.invoke(app, ["campaign", "notices", "--project", "demo"])
    assert "Reviewed page two evidence" not in ordinary.output
    assert "sha256" not in ordinary.output and "verification.md" not in ordinary.output
    detailed = runner.invoke(app, ["campaign", "notices", "--project", "demo", "--details"])
    assert "Reviewed page two evidence" in detailed.output and "sha256" in detailed.output
    assert runner.invoke(app, ["campaign", "notices", "--details"]).exit_code != 0
    assert "Reviewed page two evidence" not in runner.invoke(
        app, ["campaign", "notices", "--project", "demo", "--markdown"]
    ).output
    assert not (tmp_path / ".karakana" / "campaigns").exists()


def test_issue_rolls_back_bad_group_and_rejects_unsafe_paths(tmp_path):
    store = WorkGroupStore(tmp_path)
    with pytest.raises(ValueError, match="different checklist"):
        store.issue([group(), group(title="Conflicting")])
    assert store.list() == []
    with pytest.raises(ValueError, match="without secrets"):
        store.issue([group(title="token=private-example")])
    store.issue([group()])
    files = artifact(tmp_path)
    with pytest.raises(ValueError, match="contains no secrets"):
        store.complete("demo", "page-design", {**files, "source": ".env"}, reviewed=True)


def test_portable_notices_drop_paths_and_survive_corruption_and_skillpack_changes(tmp_path):
    write_project_context(tmp_path, "demo")
    write_project_context(tmp_path, "demo", "alternate")
    groups = WorkGroupStore(tmp_path)
    groups.issue([group()])
    groups.complete("demo", "page-design", artifact(tmp_path), reviewed=True)
    store = HandoffStore(tmp_path)
    _, snapshot = store.save(create_handoff(tmp_path, "demo"))
    text = snapshot.read_text(encoding="utf-8")
    assert "completion_notices" in json.loads(text)["continuation"]
    assert "completion_notices" not in json.loads(text)
    assert "verification.md" not in text
    groups.path.write_bytes(b"not a SQLite database")
    portable = create_handoff(tmp_path, "demo", "alternate")
    assert set(portable.completion_notices[0]) == {"project", "id", "mode", "completed_at", "state"}
    assert any("ledger is unavailable" in warning for warning in portable.warnings)


def test_credentials_in_identifiers_and_resolved_file_names_are_rejected(tmp_path):
    groups = WorkGroupStore(tmp_path)
    with pytest.raises(ValueError, match="Invalid work group"):
        groups.issue([{**group(), "id": "ghp_1234567890123456789"}])
    groups.issue([group()])
    target = tmp_path / "ghp_1234567890123456789"
    target.write_text("example", encoding="utf-8")
    alias = tmp_path / "result.md"
    try:
        alias.symlink_to(target)
    except OSError:
        pytest.skip("Symbolic links are unavailable on this host.")
    with pytest.raises(ValueError, match="contains no secrets"):
        groups.complete("demo", "page-design", {"source": str(alias), "roles": str(alias)}, reviewed=True)


def test_legacy_detailed_snapshot_is_projected_on_load_and_render(tmp_path):
    from karakana.handoffs.summary import render_handoff

    write_project_context(tmp_path)
    store = HandoffStore(tmp_path)
    handoff = create_handoff(tmp_path, "demo")
    _, path = store.save(handoff)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["continuation"]["completion_notices"] = [{
        "project": "demo", "id": "page-design", "mode": "research",
        "completed_at": "2026-12-06T12:00:00+00:00", "title": "Private group title",
        "completed_work": ["Private checklist"], "evidence": {"source": "private-path"},
    }, {"project": "other", "id": "page-design", "mode": "research",
        "completed_at": "2026-12-06T12:00:00+00:00", "title": "Other project"}]
    path.write_text(json.dumps(data), encoding="utf-8")
    loaded = store.load(handoff.handoff_id)
    assert len(loaded.completion_notices) == 1
    assert set(loaded.completion_notices[0]) == {"project", "id", "mode", "completed_at", "state"}
    output = json.dumps(loaded.to_dict()) + render_handoff(loaded)
    for private in ("Private group title", "Private checklist", "private-path", "Other project"):
        assert private not in output
    assert "Private group title" in path.read_text(encoding="utf-8")
