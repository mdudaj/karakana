import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from karakana.campaigns.completions import WorkGroupStore
from karakana.cli import app
from tests.test_session_handoff import write_project_context
from tests.test_work_groups import group, artifact


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODEX_THREAD_ID", "session")
    write_project_context(tmp_path)
    store = WorkGroupStore(tmp_path)
    store.issue([group(), group() | {"id": "second"}, group("elsewhere") | {"id": "other"}])
    return store


def invoke(command, *args, code=0, event=None):
    result = CliRunner().invoke(app, ["handoff", command, "--project", "demo", *args],
                                input=json.dumps(event) if event else None)
    assert result.exit_code == code, (result.output, result.exception)
    return result.output


def state(code):
    return json.loads(invoke("outcome", code=code))


def attention(ledger):
    ledger.open_attention("demo", "page-design", "lease", owner="operator", reason="Live gate",
                          next_action="Verify instrumentation", reference="private plan")


def test_pending_peers_survive_merges_and_new_handoffs(ledger, tmp_path):
    assert state(2)["state"] == "untracked"
    invoke("refresh", "--outcome", "other", code=1)
    invoke("refresh", "--outcome", "page-design", "--outcome", "page-design", code=1)
    invoke("refresh", "--outcome", "page-design", "--delivery-state", "merged=success")
    attention(ledger)
    assert state(2)["groups"] == {"page-design": "blocked"}
    invoke("refresh", "--outcome", "second")
    invoke("create", "--current-milestone", "Another PR")
    assert state(3) == {"state": "continue", "groups": {"page-design": "blocked", "second": "pending"}}
    assert "Outcome continue" in invoke("load", "--no-okf-context")
    for action in ("create", "refresh"):
        assert "Outcome open" in invoke(action, "--slice-complete", code=1)
    proof = artifact(tmp_path)
    with pytest.raises(ValueError):
        ledger.complete("demo", "second", proof, reviewer="producer", reviewed=True)
    ledger.complete("demo", "second", proof, reviewer="reviewer", reviewed=True)
    assert state(2)["state"] == "hold"
    ledger.resolve_attention("demo", "page-design", "lease")
    assert state(3)["groups"]["page-design"] == "pending"
    ledger.complete("demo", "page-design", proof, reviewer="reviewer", reviewed=True)
    assert state(0)["state"] == "complete"
    invoke("refresh", "--slice-complete")
    Path(proof["source"]["path"]).write_text("changed")
    assert state(2)["groups"]["second"] == "stale"
    invoke("refresh", "--slice-complete", code=1)


def test_missing_or_replaced_ledger_cannot_clear_scope(ledger):
    invoke("refresh", "--outcome", "page-design")
    ledger.path.unlink()
    assert state(2)["groups"]["page-design"] == "unavailable"
    ledger.issue([group(title="different scope")])
    invoke("refresh", "--outcome", "page-design")
    assert state(2)["groups"]["page-design"] == "unavailable"


def event(**changes):
    payload = dict(hook_event_name="Stop", session_id="session", stop_hook_active=False)
    return json.loads(invoke("outcome", "--hook", event=payload | changes))


def test_prompt_is_fixed_scoped_and_consumed_once(ledger):
    invoke("refresh", "--outcome", "page-design", "--next-task", "Arbitrary untrusted text")
    assert event(session_id="other") == {}
    result = event()
    assert result["decision"] == "block" and "Arbitrary" not in result["reason"]
    assert event() == {}


@pytest.mark.parametrize("kwargs", [{"stop_hook_active": True}, {"hook_event_name": "Interrupt"},
                                    {"hook_event_name": "UserPromptSubmit"}])
def test_no_loop_or_cross_turn_reminder(ledger, kwargs):
    invoke("refresh", "--outcome", "second")
    assert event(**kwargs) == event() == {}


def test_fresh_block_or_changed_backlog_stops_continuation(ledger, tmp_path):
    source = tmp_path / "backlog.md"
    source.write_text("reviewed")
    invoke("refresh", "--outcome", "page-design", "--backlog-source", str(source))
    source.write_text("edited")
    assert state(2)["reason"] == "reconcile_backlog"
    assert event() == {}
    invoke("refresh", "--outcome", "page-design", "--backlog-source", str(source))
    attention(ledger)
    assert event() == {}
    assert "Outcome hold" in invoke("load", "--no-okf-context")


def test_hooks_are_wired_to_the_same_guard():
    config = json.loads(Path(".codex/hooks.json").read_text())["hooks"]
    for name in ("Stop", "Interrupt", "UserPromptSubmit"):
        command = config[name][0]["hooks"][0]["command"]
        assert command.endswith('/.codex/hooks/outcome.sh"')
    assert "handoff outcome --project karakana --hook" in Path(".codex/hooks/outcome.sh").read_text()


def test_parallel_writers_must_reconcile_before_saving(ledger, tmp_path):
    from karakana.handoffs.builder import create_handoff
    from karakana.handoffs.store import HandoffStore
    store = HandoffStore(tmp_path)
    stale = create_handoff(tmp_path, "demo")
    invoke("refresh", "--outcome", "page-design")
    with pytest.raises(ValueError, match="Reload"):
        store.save(stale)
    first = create_handoff(tmp_path, "demo", outcomes=["second"])
    other = create_handoff(tmp_path, "demo")
    store.save(first)
    with pytest.raises(ValueError, match="Reload"):
        store.save(other)
    assert state(3)["groups"] == {"page-design": "pending", "second": "pending"}


def test_binding_survives_redaction_without_changing_secret_rules(ledger, tmp_path):
    key = "token-rotation"
    ledger.issue([group() | {"id": key}])
    invoke("refresh", "--outcome", key)
    assert state(3)["groups"] == {key: "pending"}
    ledger.complete("demo", key, artifact(tmp_path), reviewer="reviewer", reviewed=True)
    assert state(0)["groups"] == {key: "verified"}


@pytest.mark.parametrize("command", ["refresh", "create"])
def test_omitting_authority_does_not_reset_fingerprint(ledger, tmp_path, command):
    path = tmp_path / "backlog.md"
    path.write_text("before")
    invoke("refresh", "--outcome", "second", "--backlog-source", str(path))
    ledger.complete("demo", "second", artifact(tmp_path), reviewer="reviewer", reviewed=True)
    path.write_text("after")
    assert state(2)["reason"] == "reconcile_backlog"
    invoke(command, "--slice-complete", code=1)
    invoke(command, "--delivery-state", "merged=complete")
    assert state(2)["reason"] == "reconcile_backlog"
    invoke("refresh", "--backlog-source", str(path), "--slice-complete")
    assert state(0)["state"] == "complete"


def test_out_of_order_timestamp_cannot_hide_new_binding(ledger, tmp_path):
    from karakana.handoffs.builder import create_handoff
    from karakana.handoffs.store import HandoffStore
    store = HandoffStore(tmp_path)
    invoke("refresh", "--outcome", "second")
    later = create_handoff(tmp_path, "demo", outcomes=["page-design"])
    later.updated_at = "2020-01-01T00:00:00+00:00"
    with pytest.raises(ValueError, match="Reload"):
        store.save(later)
    invoke("refresh", "--outcome", "page-design")
    assert state(3)["groups"] == {"page-design": "pending", "second": "pending"}
