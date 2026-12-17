"""Synthetic decisions exercise only a disposable local roster journal."""

from concurrent.futures import ThreadPoolExecutor
import json
import time

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.preview.controller import run_preview
from karakana.campaigns.delivery.proposals import active, propose, read, transition
from karakana.campaigns.delivery.recovery import Journal
from karakana.cli import app


@pytest.fixture
def draft(tmp_path):
    journal = Journal(tmp_path)
    run = run_preview(tmp_path, learning=True)["run"]
    return journal, run, propose(journal, [run]).proposal_id


def decision(journal, identity):
    binding = transition(journal, identity, "publish")["binding"]
    return dict(project="roster", role="human", binding=binding, reviewer="fixture-reviewer",
                verdict="approved", reference="https://github.com/mdudaj/karakana/pull/999999",
                until=int(time.time()) + 500)


def publish(journal, identity, receipt):
    return transition(journal, identity, "publish", apply=receipt["binding"], review=receipt)


def test_private_publication_replay_and_rollback(draft, tmp_path):
    journal, run, identity = draft
    receipt = decision(journal, identity)
    assert active(journal, "roster")["active"] is None
    first = publish(journal, identity, receipt)
    assert first["status"] == "published"
    assert read(journal, identity).status == "accepted"
    assert publish(journal, identity, receipt)["revision"] == first["revision"]
    current = active(Journal(tmp_path), "roster")
    assert current["active"] == identity and "import" in current["guidance"]
    assert run not in json.dumps(current)
    assert "fixture-reviewer" not in json.dumps(current)
    with pytest.raises(ValueError, match="only private"):
        active(journal, "foreign")
    with pytest.raises(ValueError, match="decided"):
        read(journal, identity, reason="stale")
    undo = transition(journal, identity, "rollback")["binding"]
    rolled = transition(journal, identity, "rollback", apply=undo)
    assert rolled["active"] is None and rolled["revision"] != first["revision"]
    assert transition(journal, identity, "rollback", apply=undo)["status"] == "replayed"
    assert publish(journal, identity, receipt)["status"] == "replayed"
    assert active(journal, "roster")["active"] is None
    assert not (tmp_path / "ubongo").exists()
    actions = [e["action"] for e in journal.history(run)]
    assert actions.count("roster-publish") == actions.count("roster-rollback") == 1
    assert journal.resume(run)["ready_to_finish"]


@pytest.mark.parametrize("change", [dict(project="foreign"), dict(role="technical"), dict(reviewer="local-preview"),
                                    dict(verdict="rejected"), dict(until=0), dict(binding="x" * 64),
                                    dict(reference="https://github.com/other/project/pull/12"),
                                    dict(content="unreviewed")])
def test_wrong_or_stale_review_is_held(draft, change):
    journal, _, identity = draft
    receipt = decision(journal, identity)
    with pytest.raises(ValueError):
        transition(journal, identity, "publish", apply=receipt["binding"], review=receipt | change)
    assert active(journal, "roster")["active"] is None


def test_rejection_and_replay_conflict(draft):
    journal, _, identity = draft
    receipt = decision(journal, identity)
    read(journal, identity, reason="insufficient-evidence")
    with pytest.raises(ValueError, match="decided"):
        publish(journal, identity, receipt)
    assert active(journal, "roster")["active"] is None


def test_concurrent_approvals_cannot_overwrite_and_old_base_stays_stale(draft, tmp_path):
    journal, _, identity = draft
    another = run_preview(tmp_path, learning=True)["run"]
    other = propose(journal, [another]).proposal_id
    requests = {item: decision(journal, item) for item in (identity, other)}
    with ThreadPoolExecutor(2) as pool:
        results = {item: pool.submit(publish, journal, item, review) for item, review in requests.items()}
    current = active(journal, "roster")["active"]
    assert results[current].result()["status"] == "published"
    loser, = set(results) - {current}
    assert isinstance(results[loser].exception(), ValueError)
    with pytest.raises(ValueError, match="Conflicting"):
        publish(journal, current, requests[current] | dict(reviewer="other"))
    fresh = propose(journal, [another]).proposal_id
    assert fresh not in requests
    publish(journal, fresh, decision(journal, fresh))
    assert active(journal, "roster")["active"] == fresh
    with pytest.raises(ValueError):
        transition(journal, current, "rollback")
    undo = transition(journal, fresh, "rollback")["binding"]
    transition(journal, fresh, "rollback", apply=undo)
    assert active(journal, "roster")["active"] == current
    with pytest.raises(ValueError, match="Stale"):
        publish(journal, loser, requests[loser])


def test_revoked_evidence_cannot_be_reused(draft):
    journal, run, identity = draft
    receipt = decision(journal, identity)
    publish(journal, identity, receipt)
    journal.control(run, 1, dict(state="revoked", reason="withdrawn"))
    with pytest.raises(ValueError, match="current roster"):
        active(journal, "roster")
    undo = transition(journal, identity, "rollback")["binding"]
    assert transition(journal, identity, "rollback", apply=undo)["active"] is None


def test_cli_dry_run_and_explicit_publication(draft, tmp_path, monkeypatch):
    journal, run, identity = draft
    monkeypatch.chdir(tmp_path)
    cli = CliRunner()
    args = ["delivery", "proposal"]
    preview = cli.invoke(app, args + ["publish", identity])
    assert json.loads(preview.output)["status"] == "local"
    receipt = decision(journal, identity)
    request = args + ["publish", identity, "--apply", receipt["binding"]]
    assert cli.invoke(app, request).exit_code == 2
    path = tmp_path / "review.json"
    path.write_text(json.dumps(receipt))
    result = cli.invoke(app, request + ["--review", str(path)])
    assert result.exit_code == 0, result.output
    assert json.loads(cli.invoke(app, args + ["active", "--project", "roster"]).output)["active"] == identity
    assert cli.invoke(app, args + ["active", "--project", "other"]).exit_code == 2
    assert journal.resume(run)["ready_to_finish"]


@pytest.mark.parametrize("invalidate", ["revoke", "missing"])
def test_rollback_clears_when_predecessor_is_no_longer_safe(draft, tmp_path, invalidate):
    journal, first_run, first = draft
    publish(journal, first, decision(journal, first))
    second_run = run_preview(tmp_path, learning=True)["run"]
    second = propose(journal, [second_run]).proposal_id
    publish(journal, second, decision(journal, second))
    stale = transition(journal, second, "rollback")
    assert stale["target"] == first
    if invalidate == "revoke":
        journal.control(first_run, 1, dict(state="revoked", reason="withdrawn"))
    else:
        (journal.path.parent / f"draft-{first_run}.json").unlink()
    clear = transition(journal, second, "rollback")
    assert clear["target"] is None and clear["binding"] != stale["binding"]
    assert clear["fallback"] == "empty-guidance"
    with pytest.raises(ValueError, match="binding"):
        transition(journal, second, "rollback", apply=stale["binding"])
    assert active(journal, "roster")["active"] == second
    transition(journal, second, "rollback", apply=clear["binding"])
    assert active(journal, "roster")["active"] is None
