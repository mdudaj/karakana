"""M4 uses a disposable journal and a deterministic fake GitHub transport."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import runpy
import time

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery.preview.controller import run_preview
from karakana.campaigns.delivery.pull_request import github
from karakana.campaigns.delivery.pull_request.controller import Publication, deliver, inspect
from karakana.campaigns.delivery.proposals import propose, read
from karakana.cli import app


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    return run_preview(tmp_path_factory.mktemp("roster"))


@pytest.fixture
def spec(preview):
    prepare = runpy.run_path(str(Path(__file__).parents[1] / "docs/examples/pr-roster.py"))["prepare"]
    destination = dict(repo="example/karakana", branch="feat/roster", base="main", title="Roster trial",
                       evidence="docs/roster.md", reviewer="owner")
    return prepare(destination, "a" * 40, "b" * 40, preview, 100)


def check(name, status="COMPLETED", conclusion="SUCCESS"):
    return dict(__typename="CheckRun", name=name, status=status, conclusion=conclusion,
                checkSuite=dict(app=dict(slug="github-actions"),
                                workflowRun=dict(event="pull_request", createdAt="2026-12-01T12:00:01Z")))


class Remote:
    def __init__(self):
        self.repo = dict(nameWithOwner="example/karakana", head=dict(target=dict(oid="a" * 40)),
                         base=dict(target=dict(oid="b" * 40)), evidence=dict(byteSize=10),
                         pullRequests=dict(totalCount=0, nodes=[]))
        self.contexts = dict(pageInfo=dict(hasNextPage=False), nodes=[check("skill-eval"), check("pr-review")])
        self.calls = []
        self.failure = None

    def api(self, endpoint, data):
        if endpoint == "graphql":
            assert data["variables"]["head"] == "refs/heads/feat/roster"
            return dict(data=dict(repository=self.repo))
        assert endpoint == "repos/example/karakana/pulls"
        self.calls.append(data)
        if self.failure == "absent":
            raise github.Unavailable()
        last = dict(oid="a" * 40, statusCheckRollup=dict(contexts=self.contexts))
        self.pr = dict(state="OPEN", number=17, body=data["body"], isDraft=False,
                       headRepository=dict(nameWithOwner=self.repo["nameWithOwner"]),
                       headRefName=data["head"], baseRefName=data["base"], headRefOid=last["oid"],
                       baseRefOid="b" * 40, commits=dict(nodes=[dict(commit=last)]),
                       author=dict(login="writer", __typename="User"), reviewDecision=None, createdAt="2026-12-01T12:00:00Z",
                       reviews=dict(nodes=[], pageInfo=dict(hasNextPage=False)))
        self.repo["pullRequests"] = dict(totalCount=1, nodes=[self.pr])
        if self.failure:
            raise self.failure()


@pytest.fixture
def remote(monkeypatch):
    remote = Remote()
    monkeypatch.setattr(github, "_api", remote.api)
    return remote


@pytest.fixture
def publish(tmp_path, spec):
    binding = inspect(spec, 100)["approval"]

    def invoke(tick=100, monitor=False, **opts):
        return deliver(tmp_path, spec, publish=None if monitor else binding,
                       monitor=monitor, clock=lambda: tick, **opts)

    return invoke


def test_dry_run_and_opt_in(tmp_path, spec, remote, monkeypatch):
    monkeypatch.chdir(tmp_path)
    spec["snapshot"]["valid_until"] = int(time.time()) + 120
    for event in spec["snapshot"]["events"]:
        event["until"] = spec["snapshot"]["valid_until"]
    path = tmp_path / "input.json"
    path.write_text(json.dumps(spec))
    args = ["delivery", "pr", str(path), "--json"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["status"] == "local"
    assert not (tmp_path / ".karakana").exists()
    assert CliRunner().invoke(app, args + ["--publish", "wrong"]).exit_code == 2
    assert CliRunner().invoke(app, args + ["--monitor"]).exit_code == 2
    assert not remote.calls


@pytest.mark.parametrize("case", ["grant", "scope", "simulation", "missing", "expired", "merge", "unsafe"])
def test_unverified_or_unscoped_never_publishes(spec, remote, publish, case):
    plan = spec["snapshot"]
    if case == "grant":
        plan["grants"].remove("publish")
    elif case == "scope":
        spec["destination"]["repo"] = "foreign/karakana"
    elif case == "simulation":
        plan["events"][1]["kind"] = "simulation"
    elif case == "missing":
        plan["events"].pop()
    elif case == "expired":
        plan["valid_until"] = 100
    elif case == "merge":
        plan["grants"].append("merge")
    else:
        spec["destination"]["branch"] = "../other"
    with pytest.raises(ValueError):
        publish()
    assert not remote.calls


def test_lost_response_one_pr_one_notice(publish, remote, tmp_path):
    remote.failure = github.Unavailable
    first = publish()
    assert first["status"] == "complete" and first["review"] == "pending"
    assert first["url"].endswith("/pull/17")
    assert first["notice"] == publish(101, monitor=True)["notice"] == publish(102)["notice"]
    assert len(remote.calls) == 1
    assert "preview/" not in remote.calls[0]["body"]
    history = Publication(tmp_path).history(first["run"])
    assert [r["action"] for r in history].count("complete") == 1
    assert [r["action"] for r in history].count("intent") == 1


def test_crash_after_create_before_receipt(publish, remote):
    remote.failure = KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        publish()
    assert publish(105)["status"] == "waiting"
    assert publish(161, monitor=True)["status"] == "complete"
    assert len(remote.calls) == 1


def test_unconfirmed_write_is_never_repeated(remote, publish):
    remote.failure = "absent"
    with pytest.raises(github.Unavailable, match="Unconfirmed"):
        publish()
    for tick in (161, 250):
        with pytest.raises(ValueError, match="No confirmed"):
            publish(tick)
    assert len(remote.calls) == 1


def test_watch_wakes_on_success(monkeypatch, publish, remote):
    remote.contexts["nodes"][0] = check("skill-eval", "IN_PROGRESS", None)
    monkeypatch.setattr("time.sleep", lambda _: remote.contexts["nodes"].__setitem__(0, check("skill-eval")))
    assert publish(watch=10)["status"] == "complete"
    assert len(remote.calls) == 1


def test_checks_can_regress_as_a_batch(publish, remote, tmp_path):
    result = publish()
    remote.contexts["nodes"] = [check("skill-eval", conclusion="FAILURE")]
    fresh = publish(101)
    assert fresh["status"] == "repair" and fresh["notice"] is None
    assert fresh["checks"] == {"skill-eval": "fail", "pr-review": "missing"}
    remote.contexts["nodes"] = []
    assert publish(102)["status"] == "waiting"
    remote.contexts["nodes"] = [check("pr-review"), check("skill-eval")]
    assert publish(103)["notice"] == result["notice"]
    remote.repo["base"]["target"]["oid"] = "d" * 40
    with pytest.raises(ValueError, match="changed base"):
        publish(104)
    assert not Publication(tmp_path, clock=lambda: 105).resume(result["run"])["ready_to_finish"]


@pytest.mark.parametrize("case", ["closed", "draft", "head", "marker", "duplicate", "truncated",
                                  "provider", "old", "stale", "missing-file", "number", "different-event"])
def test_ambiguous_or_stale_never_republishes(remote, publish, case):
    publish()
    suite = remote.contexts["nodes"][0]["checkSuite"]
    if case == "closed":
        remote.pr["state"] = "CLOSED"
    elif case == "draft":
        remote.pr["isDraft"] = True
    elif case == "head":
        remote.pr["headRefOid"] = "b" * 40
    elif case == "marker":
        remote.pr["body"] = ""
    elif case == "duplicate":
        remote.contexts["nodes"].append(check("pr-review"))
    elif case == "truncated":
        remote.contexts["pageInfo"]["hasNextPage"] = True
    elif case == "provider":
        suite["app"]["slug"] = "other"
    elif case == "old":
        suite["workflowRun"]["createdAt"] = "2026-10-10T12:00:01Z"
    elif case == "stale":
        remote.pr["commits"]["nodes"][0]["commit"]["oid"] = "c" * 40
    elif case == "missing-file":
        remote.repo["evidence"] = None
    elif case == "number":
        remote.pr["number"] = 55
    else:
        suite["workflowRun"]["event"] = "push"
    with pytest.raises(ValueError):
        publish(110)
    assert len(remote.calls) == 1


def test_review_is_informational_and_scoped(remote, publish):
    publish()
    review = dict(author=dict(login="writer", __typename="User"), commit=dict(oid="a" * 40), state="APPROVED")
    remote.pr["reviews"]["nodes"] = [review, dict(review, author=dict(login="reader", __typename="User"), commit=dict(oid="b" * 40))]
    assert publish()["review"] == "pending"
    review["author"] = dict(login="reader", __typename="User")
    assert publish()["review"] == "approval-recorded"
    review["state"] = "CHANGES_REQUESTED"
    result = publish()
    assert result["review"] == "changes-requested" and result["status"] == "complete"
    assert len(remote.calls) == 1


def test_revoke_and_supersede_poll(remote, publish, tmp_path):
    result = publish()
    journal = Publication(tmp_path, clock=lambda: 101)
    args = result["run"], result["binding"]
    journal.refresh(*args, "first")
    journal.refresh(*args, "second")
    with pytest.raises(ValueError, match="Superseded"):
        journal.refresh(*args, "first", pr=17, checks=result["checks"], review="pending")
    journal.control(result["run"], 1, {"state": "revoked", "reason": "withdrawn"})
    with pytest.raises(ValueError, match="authority"):
        publish(110)
    assert len(remote.calls) == 1


def test_private_parallel_proposals_and_one_decision(tmp_path):
    runs = [run_preview(tmp_path, learning=True)["run"] for _ in range(2)]
    journal = Publication(tmp_path)
    with ThreadPoolExecutor(2) as pool:
        proposals = list(pool.map(lambda r: propose(journal, r), [runs, runs[:1]]))
    assert proposals[0].proposal_id != proposals[1].proposal_id
    for item in proposals:
        assert read(journal, item.proposal_id).to_dict() == item.to_dict()
        assert "foreign section excluded" in item.warnings[-1]
    identity = proposals[0].proposal_id
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(read, journal, identity, reason=r) for r in ("regression", "stale")]
    assert sum(f.exception() is None for f in futures) == 1
    assert propose(journal, runs[::-1]).status == "rejected"
    assert read(journal, proposals[1].proposal_id).status == "ready_for_review"
    assert not (tmp_path / "ubongo").exists()
    assert all(journal.resume(run)["ready_to_finish"] for run in runs)


def test_learning_cannot_trust_draft_alone(tmp_path):
    run = run_preview(tmp_path, learning=True)["run"]
    journal = Publication(tmp_path)
    path = journal.path.parent / f"draft-{run}.json"
    source = json.loads(path.read_text())
    for bad in (source | {"project": "foreign"}, source | {"receipt": "wrong"}, deepcopy(source)):
        if bad == source:
            bad["observations"]["full"]["retry"] = 999
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            propose(journal, [run])
    with pytest.raises(ValueError):
        propose(journal, [run, run])
    assert journal.resume(run)["ready_to_finish"]


def test_changed_grant_expiry_requires_new_opt_in(spec, publish, remote):
    spec["snapshot"]["valid_until"] += 1
    with pytest.raises(ValueError, match="--publish"):
        publish()
    assert not remote.calls


def test_no_bot_review_credit(remote, publish):
    publish()
    remote.pr["reviews"]["nodes"].append(dict(state="APPROVED", author=dict(login="robot", __typename="Bot"),
                                              commit=dict(oid="a" * 40)))
    assert publish()["review"] == "pending"


def test_watch_retries_transient_reads(remote, publish, monkeypatch):
    original = github.lookup
    calls = []

    def transient(*args):
        calls.append(1)
        if len(calls) in (1, 4):
            raise github.Unavailable()
        return original(*args)

    monkeypatch.setattr(github, "lookup", transient)
    monkeypatch.setattr("time.sleep", lambda _: None)
    assert publish(watch=10)["status"] == "complete"
    assert publish(watch=10)["status"] == "complete"
    assert len(remote.calls) == 1


@pytest.fixture
def delegated(preview):
    prepare = runpy.run_path(str(Path(__file__).parents[1] / "docs/examples/pr-roster.py"))["prepare"]
    destination = dict(repo="example/karakana", branch="feat/roster", base="main", title="Roster trial",
                       evidence="docs/roster.md", reviewer="technical", workers=["implementer", "tester"])
    return prepare(destination, "a" * 40, "b" * 40, preview, 100)


@pytest.fixture
def desk(tmp_path, remote, delegated):
    from karakana.campaigns.delivery.pull_request.reviews import Reviews

    clock = [100]
    approval = inspect(delegated, 100)["approval"]
    journal = Reviews(tmp_path, clock=lambda: clock[0])

    def refresh():
        return deliver(tmp_path, delegated, publish=approval, clock=journal.clock)

    return journal, refresh, clock


def reply(claim, verdict="pass"):
    return {key: claim[key] for key in ("request", "head", "base")} | dict(
        actor=claim["ticket"]["actor"], attempt=claim["ticket"]["attempt"], verdict=verdict,
        evidence="Inspected the pinned diff and verified the retry tests.")


def test_request_while_ci_pending_and_reuse_after_restart(desk, remote):
    journal, refresh, clock = desk
    remote.contexts["nodes"] = []
    first = refresh()
    run = first["run"]
    request = first["independent"]
    assert first["status"] == "waiting" and request["action"] == "delegate"
    assert request["head"] in request["assignment"] and request["base"] in request["assignment"]
    assert refresh()["independent"] == request
    claim = journal.claim(run, "outside")
    assert refresh()["independent"]["action"] == "reviewing"
    result = journal.submit(run, reply(claim))
    assert journal.submit(run, reply(claim)) == result
    assert result["action"] == "passed"
    clock[0] += 901
    remote.contexts["nodes"] = [check("skill-eval"), check("pr-review")]
    completed = refresh()
    assert completed["status"] == "complete" and completed["independent"] == result
    assert completed["review"] == "pending"
    actions = [event["action"] for event in journal.history(run)]
    for action in ("review-request", "review-claim", "review-result", "complete"):
        assert actions.count(action) == 1
    assert len(remote.calls) == 1


def test_human_only_path_cannot_be_delegated(publish, remote, tmp_path):
    from karakana.campaigns.delivery.pull_request.reviews import Reviews

    result = publish()
    assert result["independent"] is None
    with pytest.raises(ValueError, match="No active"):
        Reviews(tmp_path, clock=lambda: 101).claim(result["run"], "reviewer")


@pytest.mark.parametrize("actor", ["Implementer", "tester", "writer", "github-publisher", "roster-controller"])
def test_no_self_review(desk, actor):
    journal, refresh, _ = desk
    run = refresh()["run"]
    with pytest.raises(ValueError, match="different independent|Workers cannot review"):
        journal.claim(run, actor)
    assert refresh()["independent"]["action"] == "delegate"


def test_single_reviewer_ownership(desk):
    journal, refresh, _ = desk
    run = refresh()["run"]
    with ThreadPoolExecutor(2) as pool:
        results = [pool.submit(journal.claim, run, name) for name in ("reader1", "reader2")]
    assert sum(f.exception() is None for f in results) == 1
    assert refresh()["independent"]["action"] == "reviewing"


@pytest.mark.parametrize("field", ["request", "actor", "attempt", "head", "base", "verdict", "evidence"])
def test_wrong_or_incomplete_review_cannot_pass(desk, field):
    journal, refresh, _ = desk
    run = refresh()["run"]
    claim = journal.claim(run, "reader")
    with pytest.raises(ValueError):
        journal.submit(run, reply(claim) | {field: "wrong"})
    assert refresh()["independent"]["action"] == "reviewing"


@pytest.mark.parametrize(("verdict", "action"), [("repair", "repair"), ("decision", "escalate"),
                                                  ("authority", "escalate")])
def test_route_reviewer_findings_without_widening_pr_scope(desk, verdict, action):
    journal, refresh, _ = desk
    run = refresh()["run"]
    claim = journal.claim(run, "reader")
    journal.submit(run, reply(claim, verdict) | {"evidence": "The migration would lose existing rows."})
    with pytest.raises(ValueError, match="conflicting"):
        journal.submit(run, reply(claim))
    report = refresh()
    assert report["independent"]["action"] == action
    assert report["status"] == "complete" and report["review"] == "pending"


@pytest.mark.parametrize("timeout", [True, False])
def test_reassign_once_then_surface_unavailability(desk, timeout):
    journal, refresh, clock = desk
    run = refresh()["run"]
    for actor, action in [("reader", "delegate"), ("fallback", "escalate")]:
        claim = journal.claim(run, actor)
        if timeout:
            clock[0] += 901
        else:
            journal.submit(run, reply(claim, "unavailable") | {"evidence": "Cannot access the candidate."})
        assert refresh()["independent"]["action"] == action
        with pytest.raises(ValueError):
            journal.submit(run, reply(claim))
        with pytest.raises(ValueError):
            journal.claim(run, actor)
    with pytest.raises(ValueError):
        journal.claim(run, "third")


@pytest.mark.parametrize("change", ["expired", "revoked", "head"])
def test_hold_invalidates_inflight_review(desk, tmp_path, remote, change):
    journal, refresh, clock = desk
    run = refresh()["run"]
    claim = journal.claim(run, "reader")
    if change == "expired":
        clock[0] += 3600
    elif change == "revoked":
        Publication(tmp_path, clock=journal.clock).control(run, 1, dict(state="revoked", reason="stop"))
    else:
        remote.repo["head"]["target"]["oid"] = "e" * 40
        with pytest.raises(ValueError, match="changed head"):
            refresh()
    with pytest.raises(ValueError, match="No active"):
        journal.submit(run, reply(claim))


def test_reviewer_never_becomes_recovery_worker_after_evidence_expires(delegated, desk, tmp_path):
    journal, _, clock = desk
    delegated["snapshot"]["events"][0]["until"] = 110
    result = deliver(tmp_path, delegated, publish=inspect(delegated, 100)["approval"], clock=journal.clock)
    run = result["run"]
    claim = journal.claim(run, "reader")
    clock[0] = 110
    recovery = Publication(tmp_path, clock=journal.clock)
    assert recovery.resume(run)["queue"] == ["task.roster"]
    for actor in ("reader", "READER"):
        with pytest.raises(ValueError, match="Reviewer cannot be a worker"):
            recovery.claim(run, actor)
    ticket = recovery.claim(run, "other")
    recovery.begin(run, ticket["attempt"])
    recovery.finish(run, ticket["attempt"], "verified/retry")
    assert journal.submit(run, reply(claim))["action"] == "passed"
    with pytest.raises(ValueError, match="Reviewer cannot be a worker"):
        recovery.claim(run, "Reader")


def test_existing_conflicting_worker_history_blocks_review_and_replay(desk):
    journal, refresh, _ = desk
    run = refresh()["run"]
    claim = journal.claim(run, "reader")
    # Simulate a conflict recorded by a previous client before the role fence.
    from karakana.campaigns.delivery.journal import load
    with journal.transaction() as (db, now):
        load(db, run, now)
        db.execute("UPDATE attempts SET worker='READER' WHERE run=?", (run,))
    with pytest.raises(ValueError, match="Workers cannot review"):
        journal.submit(run, reply(claim))
    with pytest.raises(ValueError, match="Workers cannot review"):
        refresh()
