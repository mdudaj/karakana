from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sqlite3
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
        "lead": "dot", "task_ref": "CLOUD-001", "workers": ["producer"], "reviewer": "reviewer",
        "checklist": {"source": "Reviewed page two evidence", "roles": "Verified role-specific actions"},
    }


def artifact(root: Path):
    file = root / "verification.md"
    file.write_text("Checked both roles and followed page two.", encoding="utf-8")
    return {"source": fingerprint(file), "roles": fingerprint(file)}


def fingerprint(file):
    return {"path": str(file), "sha256": sha256(file.read_bytes()).hexdigest()}


def test_issue_and_complete_once_after_exact_checklist_review(tmp_path):
    store = WorkGroupStore(tmp_path)
    store.issue([group()])
    store.issue([group()])
    with pytest.raises(ValueError, match="different checklist"):
        store.issue([group(title="Something else")])
    files = artifact(tmp_path)
    with pytest.raises(ValueError, match="assigned reviewer must attest"):
        store.complete("demo", "page-design", files, reviewer="reviewer", reviewed=False)
    with pytest.raises(ValueError, match="Only the assigned reviewer"):
        store.complete("demo", "page-design", files, reviewer="someone-else", reviewed=True)
    with pytest.raises(ValueError, match="Only the assigned reviewer"):
        store.complete("demo", "page-design", files, reviewer="producer", reviewed=True)
    with pytest.raises(ValueError, match="exactly"):
        store.complete("demo", "page-design", {"roles": files["roles"]}, reviewer="reviewer", reviewed=True)
    with pytest.raises(ValueError, match="existing"):
        store.complete("demo", "page-design", {**files, "source": {**files["source"], "path": "missing.md"}}, reviewer="reviewer", reviewed=True)
    assert store.list(completed_only=True) == []
    completed = store.complete("demo", "page-design", files, reviewer="reviewer", reviewed=True)
    assert completed["completed_at"]
    assert len(completed["evidence"]["source"]["sha256"]) == 64
    assert WorkGroupStore(tmp_path).complete("demo", "page-design", files, reviewer="reviewer", reviewed=True) == completed
    Path(files["source"]["path"]).write_text("Changed after review.", encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the reviewed SHA-256"):
        store.complete("demo", "page-design", files, reviewer="reviewer", reviewed=True)
    changed = {check: fingerprint(Path(entry["path"])) for check, entry in files.items()}
    with pytest.raises(ValueError, match="different evidence"):
        store.complete("demo", "page-design", changed, reviewer="reviewer", reviewed=True)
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
    groups.complete("demo", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
    groups.complete("other", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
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
    complete = ["campaign", "complete", "page-design", str(verification), "--project", "demo", "--reviewer", "reviewer"]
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
        store.complete("demo", "page-design", {**files, "source": {**files["source"], "path": ".env"}}, reviewer="reviewer", reviewed=True)


def test_portable_notices_drop_paths_and_survive_corruption_and_skillpack_changes(tmp_path):
    write_project_context(tmp_path, "demo")
    write_project_context(tmp_path, "demo", "alternate")
    groups = WorkGroupStore(tmp_path)
    groups.issue([group()])
    groups.complete("demo", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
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
        groups.complete("demo", "page-design", {"source": fingerprint(alias), "roles": fingerprint(alias)}, reviewer="reviewer", reviewed=True)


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


ATTENTION = {
    "reason": "Acceptance decision required", "owner": "private-owner",
    "next_action": "Confirm the expected role", "reference": "private-reference",
}


@pytest.mark.parametrize("finish", ["resolve", "complete"])
def test_stale_attention_is_removed_from_current_handoffs(tmp_path, finish):
    write_project_context(tmp_path, "demo")
    write_project_context(tmp_path, "demo", "alternate")
    groups = WorkGroupStore(tmp_path)
    groups.issue([group(), group("other")])
    notice = groups.open_attention("demo", "page-design", "decision", **ATTENTION)
    groups.open_attention("other", "page-design", "decision", **ATTENTION)
    handoffs = HandoffStore(tmp_path)
    _, saved = handoffs.save(create_handoff(tmp_path, "demo"))
    history_bytes = saved.read_bytes()
    assert handoffs.latest("demo").completion_notices == [notice]
    assert not groups.list(completed_only=True)
    for private in (*ATTENTION.values(), "decision", "reviewer"):
        assert private not in json.dumps(json.loads(history_bytes)["continuation"]["completion_notices"])
    if finish == "resolve":
        groups.resolve_attention("demo", "page-design", "decision")
        groups.resolve_attention("demo", "page-design", "decision")
        with pytest.raises(ValueError, match="already used"):
            groups.open_attention("demo", "page-design", "decision", **ATTENTION)
        expected = []
    else:
        receipt = groups.complete("demo", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
        expected = [{"project": "demo", "id": "page-design", "mode": "research",
                     "completed_at": receipt["completed_at"], "state": "completed"}]
        with pytest.raises(ValueError, match="already completed"):
            groups.open_attention("demo", "page-design", "new", **ATTENTION)
    assert handoffs.latest("demo").completion_notices == expected
    assert create_handoff(tmp_path, "demo", "alternate").completion_notices == expected
    assert handoffs.completion_snapshot("demo")[0] == expected
    assert handoffs.completion_snapshot("other")[0][0]["state"] == "needs_attention"
    assert saved.read_bytes() == history_bytes
    assert groups.list("demo", attention=True)[0]["attention_history"][0]["closed_at"]


def test_roles_and_legacy_ledgers(tmp_path):
    store = WorkGroupStore(tmp_path)
    legacy = {k: v for k, v in group().items() if k not in ("reviewer", "workers", "lead", "task_ref")}
    store.path.parent.mkdir(parents=True)
    store.path.touch(mode=0o600)
    timestamp = "2026-12-06T12:00:00+00:00"
    evidence = '{"source":{"path":"/legacy.md","sha256":"legacy"}}'
    with sqlite3.connect(store.path) as db:
        db.execute("""CREATE TABLE work_groups (project TEXT, id TEXT, manifest TEXT, completed_at TEXT,
                   evidence TEXT, PRIMARY KEY (project, id))""")
        db.execute("INSERT INTO work_groups VALUES (?,?,?,?,?)",
                   ("demo", "page-design", json.dumps(legacy), None, None))
        archived = {**legacy, "id": "archived"}
        db.execute("INSERT INTO work_groups VALUES (?,?,?,?,?)",
                   ("demo", "archived", json.dumps(archived), timestamp, evidence))
    old_receipt = {**archived, "completed_at": timestamp, "evidence": json.loads(evidence)}
    assert store.list("demo", completed_only=True) == [old_receipt]
    with pytest.raises(ValueError, match="Assign an independent reviewer"):
        store.complete("demo", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
    with pytest.raises(ValueError, match="independent"):
        store.issue([{**group(), "reviewer": "PRODUCER"}])
    with pytest.raises(ValueError, match="independent"):
        store.assign_reviewer("demo", "page-design", "producer", ["producer"])
    with pytest.raises(ValueError, match="pending legacy groups"):
        store.assign_reviewer("demo", "archived", "reviewer", ["producer"])
    store.assign_reviewer("demo", "page-design", "reviewer", ["producer"])
    store.assign_reviewer("demo", "page-design", "reviewer", ["producer"])
    with pytest.raises(ValueError, match="pending legacy groups"):
        store.assign_reviewer("demo", "page-design", "replacement", ["producer"])
    store.complete("demo", "page-design", artifact(tmp_path), reviewer="reviewer", reviewed=True)
    assert old_receipt in store.list("demo", completed_only=True)
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT manifest FROM work_groups WHERE id='page-design'").fetchone()[0] == json.dumps(legacy)
        assert db.execute("SELECT evidence FROM work_groups WHERE id='archived'").fetchone()[0] == evidence


def test_cli_records_and_clears_attention(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    store = WorkGroupStore(tmp_path)
    store.issue([group()])
    details = tmp_path / "attention.json"
    details.write_text(json.dumps(ATTENTION), encoding="utf-8")
    args = ["campaign", "attention", "page-design", "decision", str(details), "--project", "demo"]
    first = runner.invoke(app, args)
    retry = runner.invoke(app, args)
    assert first.exit_code == retry.exit_code == 0
    assert first.output == retry.output
    portable = json.loads(first.output)
    assert set(portable) == {"project", "id", "mode", "state", "opened_at"}
    notices = ["campaign", "notices", "--project", "demo"]
    assert json.loads(runner.invoke(app, notices).output) == {"groups": [portable]}
    private = runner.invoke(app, [*notices, "--details"])
    assert all(value in private.output for value in ATTENTION.values())
    markdown = runner.invoke(app, [*notices, "--markdown", "--all"])
    assert "needs attention" in markdown.output and "Pending work groups" not in markdown.output
    assert all(value not in markdown.output for value in ATTENTION.values())
    resolve = ["campaign", "resolve-attention", "page-design", "decision", "--project", "demo"]
    assert runner.invoke(app, resolve).exit_code == 0
    assert runner.invoke(app, resolve).exit_code == 0
    assert json.loads(runner.invoke(app, notices).output) == {"groups": []}
    assert "closed_at" in runner.invoke(app, [*notices, "--all", "--details"]).output


def test_concurrent_retries_and_conflicts(tmp_path):
    store = WorkGroupStore(tmp_path)
    store.issue([group()])
    with ThreadPoolExecutor(max_workers=4) as pool:
        def open_item():
            return store.open_attention("demo", "page-design", "decision", **ATTENTION)

        opened = [future.result() for future in [pool.submit(open_item) for _ in range(4)]]
        assert opened == [opened[0]] * 4
        with pytest.raises(ValueError, match="already has open attention"):
            store.open_attention("demo", "page-design", "other", **ATTENTION)
        conflict = pool.submit(store.open_attention, "demo", "page-design", "decision",
                               **{**ATTENTION, "reason": "Different decision"})
        with pytest.raises(ValueError, match="already used"):
            conflict.result()

        first = artifact(tmp_path)
        second_path = tmp_path / "second.md"
        second_path.write_text("Alternate reviewed evidence.", encoding="utf-8")
        second = {check: fingerprint(second_path) for check in first}

        def complete(files):
            try:
                return store.complete("demo", "page-design", files, reviewer="reviewer", reviewed=True)
            except ValueError as error:
                assert "different evidence" in str(error)
                return None

        results = list(pool.map(complete, [first, second, first, second]))
        recorded = store.list("demo", completed_only=True)
        assert [result for result in results if result] == recorded * 2
        assert results.count(None) == 2
    history = store.list("demo", attention=True)[0]["attention_history"]
    assert len(history) == 1 and history[0]["closed_at"] == recorded[0]["completed_at"]


def test_portable_project_resolution_supersedes_older_skillpack(tmp_path):
    import shutil

    write_project_context(tmp_path, "demo")
    write_project_context(tmp_path, "demo", "alternate")
    groups = WorkGroupStore(tmp_path)
    groups.issue([group()])
    groups.open_attention("demo", "page-design", "decision", **ATTENTION)
    store = HandoffStore(tmp_path)
    store.save(create_handoff(tmp_path, "demo"))
    groups.resolve_attention("demo", "page-design", "decision")
    store.save(create_handoff(tmp_path, "demo", "alternate"))
    portable = HandoffStore(tmp_path / "portable")
    shutil.copytree(store.root, portable.root)
    for pack in (None, "demo", "alternate"):
        assert portable.latest("demo", pack).completion_notices == []
