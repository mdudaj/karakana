"""Interrupt a CLI controller at committed boundaries against a disposable local provider."""

import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import time

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery import continuation
from karakana.campaigns.delivery.commands import app
from karakana.campaigns.delivery.preview import runner
from karakana.campaigns.delivery.pull_request import github
from karakana.campaigns.delivery.recovery import Journal
from karakana.campaigns.manifest import digest
from tests.test_delivery_integration import host, trial  # noqa: F401
from tests.test_delivery_pr import Remote, reply


def command(*args, code=0):
    result = CliRunner().invoke(app, list(args))
    assert result.exit_code == code, result.output
    return json.loads(result.stdout) if code != 2 else result.output


def interrupt(monkeypatch, target):
    # Only the test launcher injects a signal. The restarted process uses the same journal.
    module, name = target.rsplit(".", 1)
    hook = f"""
import os, signal
from pathlib import Path
from karakana.campaigns.delivery.pull_request import github
from karakana.campaigns.delivery.pull_request.controller import Publication
from karakana.campaigns.delivery.pull_request.reviews import Reviews
from karakana.campaigns.delivery.integration import remote
owner = {module}
original = owner.{name}
def stop(*args, **kwargs):
    value = original(*args, **kwargs)
    try:
        Path("lost-{target}").touch(exist_ok=False)
    except FileExistsError:
        return value
    os.kill(os.getpid(), signal.SIGKILL)
owner.{name} = stop
"""
    monkeypatch.setattr(continuation, "_BOOT", continuation._BOOT.replace("\nchild()", hook + "\nchild()"))


@pytest.fixture
def workspace(tmp_path, trial, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args]).decode().strip()

    git("init", "-q")
    for name, data in runner.assets().items():
        path = tmp_path / "karakana/campaigns/delivery/preview" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    git("add", "karakana")
    commit = ("-c", "user.name=fixture", "-c", "user.email=fixture@example.org", "commit", "-qm")
    git(*commit, "base")
    base = git("rev-parse", "HEAD")
    Path("proof.md").write_text("Fixture acceptance record")
    git("add", "proof.md")
    git(*commit, "candidate")
    head = git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}")
    prepare = runpy.run_path(str(Path(__file__).parents[1] / "docs/examples/pr-roster.py"))["prepare"]
    destination = dict(repo="example/karakana", branch="feat/roster", base="main", title="Roster",
                       evidence="proof.md", reviewer="technical", workers=["worker"])
    spec = prepare(destination, head, base, trial, int(time.time()))
    plan = dict(mode="integrate", group="demo", repo=destination["repo"], base="main", start=base,
                branches=["feat/roster"], review="independent", checks=spec["snapshot"]["checks"],
                grant="squash", valid_until=spec["snapshot"]["valid_until"], candidates=[dict(number=17, spec=spec)])
    Path("spec").write_text(json.dumps(spec))
    Path("plan").write_text(json.dumps(plan))
    remote = Remote()
    remote.api("repos/example/karakana/pulls", dict(head="feat/roster", base="main", body=""))
    pr = remote.pr
    pr.update(id="PR_17", headRefOid=head, baseRefOid=base, mergeable="MERGEABLE", mergeStateStatus="CLEAN",
              reviewRequests=dict(totalCount=0), reviewThreads=dict(nodes=[], pageInfo=dict(hasNextPage=False)))
    pr["commits"]["nodes"][0]["commit"].update(oid=head, tree=dict(oid=tree))
    Path("provider").write_text(json.dumps(pr))
    stub = tmp_path / "gh"
    stub.write_text(f"#!{sys.executable} -I\n" + Path(__file__).with_name("integration_provider.py").read_text())
    stub.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    return (("pr", "spec", "--publish", digest(spec), "--json"),
            ("integrate", "plan", "--apply", digest(plan), "--json"))


@pytest.mark.parametrize("boundary", [
    "Publication.claim", "github.create", "Publication.finish", "Reviews.claim", "Reviews.submit",
    "remote.squash", "remote.receipt",
])
def test_controller_loss(workspace, monkeypatch, boundary):
    publish, integrate = workspace
    interrupt(monkeypatch, boundary)
    report = command(*publish)
    run = report["run"]
    assert report["independent"]["action"] == "delegate"
    claim = command("review", "claim", run, "reader")
    assert command("review", "claim", run, "reader") == claim
    Path("reply").write_text(json.dumps(reply(claim)))
    assert command("review", "submit", run, "reply")["action"] == "passed"
    assert command(*publish)["independent"]["action"] == "passed"
    done = command(*integrate)
    assert Path("lost-" + boundary).exists()
    assert done["status"] == "complete" and done["journey"]["audit"] == 1 and command(*integrate) == done
    assert Path("writes").read_text().splitlines() == ["create", "squash"]
    events = Journal(Path.cwd()).history(run)
    for action in ("review-request", "review-claim", "review-result", "complete", "intent"):
        assert sum(e["action"] == action for e in events) == 1
    assert [e["detail"]["event"] for e in events if e["action"] == "integration"] == [
        "intent", "verified", "complete"]


def test_uncertain_create_blocks_new_outcome(workspace, monkeypatch):
    publish, _ = workspace
    interrupt(monkeypatch, "Publication.begin")
    assert "Unconfirmed" in command(*publish, code=2)
    assert "Unconfirmed" in command(*publish, code=2)
    spec = json.loads(Path("spec").read_text())
    spec["snapshot"]["target"]["outcome"] = "different"
    from karakana.campaigns.delivery.readiness import evaluate
    seal = evaluate(spec["snapshot"])["binding"]
    for event in spec["snapshot"]["events"]:
        event["binding"] = seal
    Path("spec").write_text(json.dumps(spec))
    assert "earlier publication" in command("pr", "spec", "--publish", digest(spec), code=2)
    assert not Path("writes").exists()


def test_watch_exposes_delegation(workspace):
    publish, integrate = workspace
    path = Path("provider")
    pr = json.loads(path.read_text())
    pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]["nodes"] = []
    path.write_text(json.dumps(pr))
    report = command(*publish, "--watch", "60", code=3)
    pending = command(*integrate, "--watch", "60", code=3)
    assert pending["status"] == "delegate" and pending["run"] == report["run"]
    assert pending["independent"] == report["independent"]
    assert Path("writes").read_text().splitlines() == ["create"]


def test_changed_input_before_replacement(workspace, monkeypatch):
    publish, _ = workspace
    interrupt(monkeypatch, "Publication.claim")
    monkeypatch.setattr(continuation, "_BOOT", continuation._BOOT.replace(
        "    os.kill(", '    Path("spec").write_text("{}")\n    os.kill('))
    assert "input changed" in command(*publish, code=2)
    assert not Path("writes").exists()


def test_active_writer_fence(workspace):
    from karakana.campaigns.supervisor import _lock
    publish, _ = workspace
    spec = json.loads(Path("spec").read_text())
    dest = spec["destination"]
    scope = digest([dest["repo"].casefold(), dest["branch"]])
    folder = Path(".karakana/delivery")
    folder.mkdir(mode=0o700, parents=True)
    with _lock(folder / ("publisher-" + scope + ".lock")):
        assert "Another publisher" in command(*publish, code=2)
    assert not Path("writes").exists()


@pytest.mark.parametrize("change", [dict(state="revoked"), dict(state="cancelled"), dict(grants=[]),
                                    dict(ready=["inputs", "monitor"])])
def test_prior_completion_requires_authority(host, change):
    host.plan["branches"].pop()
    host.publish()
    assert host.apply()["notice"]
    Journal(host.root, clock=host.journal.clock).control(host.run, 1, dict(change, reason="withdraw"))
    with pytest.raises(ValueError, match="Grant changed"):
        host.apply()
    assert host.writes == [17]


def test_prior_withdrawal_stops_successor(host):
    host.publish()
    previous = host.run
    host.apply()
    host.publish()
    Journal(host.root, clock=host.journal.clock).control(previous, 1, dict(state="revoked", reason="stop"))
    with pytest.raises(ValueError, match="Grant changed"):
        host.apply()
    assert host.writes == [17]


@pytest.mark.parametrize("change", ["intent", "review", "attempt", "stamp", "state", "notice", "verified"])
def test_damaged_records_cannot_authorize_replay(host, change):
    host.plan["branches"].pop()
    host.publish()
    if change in ("intent", "verified"):
        host.loss = "before" if change == "intent" else None
        if host.loss:
            with pytest.raises(ValueError, match="Unconfirmed"):
                host.apply()
        else:
            host.apply()
    with sqlite3.connect(host.journal.path) as db:
        if change in ("intent", "verified"):
            db.execute("DELETE FROM history WHERE action='integration' AND json_extract(detail,'$.event')=?", (change,))
        if change == "review":
            db.execute("DELETE FROM history WHERE action='review-result'")
        if change == "attempt":
            db.execute("DELETE FROM attempts")
        if change == "stamp":
            db.execute("DELETE FROM publications")
        if change == "notice":
            db.execute("UPDATE runs SET notice=NULL")
        if change == "state":
            db.execute("UPDATE runs SET state=json_set(state,'$.generation',2)")
    writes = list(host.writes)
    with pytest.raises(ValueError, match="journal changed"):
        host.apply()
    assert host.writes == writes and len(host.pulls) == 1


def test_claim_recovery_does_not_extend_lease(host):
    host.publish(review=False)
    first = host.journal.claim(host.run, "reader")
    host.now += 200
    assert host.journal.claim(host.run, "reader") == first
    host.now = first["ticket"]["until"]
    with pytest.raises(ValueError, match="different independent"):
        host.journal.claim(host.run, "reader")
    second = host.journal.claim(host.run, "backup")
    assert second["ticket"]["attempt"] != first["ticket"]["attempt"]
    with pytest.raises(ValueError, match="Stale"):
        host.journal.submit(host.run, reply(first))
    assert not host.writes


@pytest.mark.parametrize("code,count", [(-9, 3), (-15, 1), (-2, 1), (1, 1)])
def test_bounded_replacement(tmp_path, monkeypatch, code, count):
    requests = []

    def stopped(*args, **kwargs):
        requests.append(json.loads(kwargs["input"]))
        return subprocess.CompletedProcess([], code)

    monkeypatch.setattr(subprocess, "run", stopped)
    with pytest.raises(ValueError):
        continuation.supervise(tmp_path, "claim", run="test", actor="reader")
    assert len(requests) == count and all(req == requests[0] for req in requests)


def test_watch_recovers_receipt_read(host, monkeypatch):
    from karakana.campaigns.delivery.integration import remote
    host.plan["branches"].pop()
    host.publish()
    receipt = remote.receipt
    reads = []

    def intermittent(plan, intent):
        reads.append(intent["operation"])
        if len(reads) == 1:
            raise github.Unavailable()
        return receipt(plan, intent)

    monkeypatch.setattr(time, "sleep", lambda _: None)
    monkeypatch.setattr(remote, "receipt", intermittent)
    assert host.apply(watch=60)["status"] == "complete"
    assert len(reads) == 3 and len(set(reads)) == 1 and host.writes == [17]


@pytest.mark.parametrize("stage", ["successor", "complete"])
@pytest.mark.parametrize("missing", ["inputs", "ci", "review"])
def test_all_predecessor_gates_remain_required(host, stage, missing):
    if stage == "complete":
        host.plan["branches"].pop()
    host.publish()
    first = host.run
    ready = [key for key in host.entry["spec"]["snapshot"]["ready"] if key != missing]
    host.apply()
    if stage == "successor":
        host.publish()
    journal = Journal(host.root, clock=host.journal.clock)
    assert journal.control(first, 1, dict(ready=ready, reason="withdraw"))["holds"]
    with pytest.raises(ValueError, match="Grant changed"):
        host.apply()
    assert host.writes == [17]


@pytest.mark.parametrize("elapsed", [0, 61])
def test_legacy_unknown_branch_holds_new_publication(workspace, elapsed):
    from karakana.campaigns.delivery.readiness import evaluate

    publish, _ = workspace
    plan = json.loads(Path("spec").read_text())["snapshot"]
    plan["target"]["outcome"] = "earlier"
    plan["tasks"][0]["repo"] = "previous"
    plan["capacity"]["slots"] = 2
    binding = evaluate(plan)["binding"]
    for event in plan["events"]:
        event["binding"] = binding
    # The pre-H8 publisher used this generic schema without a protected branch identity.
    legacy = Journal(Path.cwd(), clock=lambda: time.time() - elapsed)
    run = legacy.start(plan)["run"]
    ticket = legacy.claim(run, "github-publisher")
    legacy.begin(run, ticket["attempt"])
    assert "Unscoped publication intent" in command(*publish, code=2)
    assert not Path("writes").exists()


def test_missing_confirmed_pr_holds_replacement(workspace):
    from karakana.campaigns.delivery.readiness import evaluate

    publish, _ = workspace
    original = command(*publish)
    path = Path("provider")
    pr = json.loads(path.read_text())
    pr["body"] = ""
    path.write_text(json.dumps(pr))
    spec = json.loads(Path("spec").read_text())
    spec["snapshot"]["target"]["outcome"] = "replacement"
    binding = evaluate(spec["snapshot"])["binding"]
    for event in spec["snapshot"]["events"]:
        event["binding"] = binding
    Path("spec").write_text(json.dumps(spec))
    assert "previous PR receipt" in command("pr", "spec", "--publish", digest(spec), code=2)
    # A verified repair links a new marker to the same PR. It never inherits the first review.
    local = command("pr", "spec", "--json")
    pr["body"] = local["marker"] + " " + local["evidence"]
    path.write_text(json.dumps(pr))
    path.write_text(json.dumps(dict(pr, number=18)))
    assert "PR changed during confirmation" in command("pr", "spec", "--monitor", "--json", code=2)
    path.write_text(json.dumps(pr))
    repair = command("pr", "spec", "--monitor", "--json")
    assert repair["independent"]["action"] == "delegate" and repair["run"] != original["run"]
    assert Path("writes").read_text().splitlines() == ["create"]


@pytest.mark.parametrize("action", ["publish", "integrate"])
def test_launcher_termination_stops_dispatch(workspace, action):
    import fcntl
    import signal

    publish, integrate = workspace
    if action == "integrate":
        run = command(*publish)["run"]
        claim = command("review", "claim", run, "reader")
        Path("reply").write_text(json.dumps(reply(claim)))
        command("review", "submit", run, "reply")
    stub = Path("gh")
    stub.write_text(stub.read_text().replace("    data = json.load(sys.stdin)", """
    data = json.load(sys.stdin)
    import time
    Path("lookup").touch()
    for _ in range(1000):
        if Path("continue").exists():
            break
        time.sleep(.01)
    else:
        raise SystemExit(1)
"""))
    env = dict(os.environ, PYTHONPATH=str(Path(continuation.__file__).resolve().parents[3]))
    args = publish if action == "publish" else integrate
    with subprocess.Popen([sys.executable, "-P", "-m", "karakana", "delivery", *args], env=env) as launcher:
        try:
            deadline = time.monotonic() + 10
            while not Path("lookup").exists():
                assert launcher.poll() is None and time.monotonic() < deadline
                time.sleep(.01)
            launcher.terminate()
            assert launcher.wait(timeout=5) == -signal.SIGTERM
        finally:
            Path("continue").touch()

    # Wait for the orphan to release its writer lock before asserting absence.
    folder = Path(".karakana/delivery")
    lock = next(folder.glob("publisher-*.lock")) if action == "publish" else folder / "integration.lock"
    with lock.open() as stream:
        deadline = time.monotonic() + 10
        while True:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                assert time.monotonic() < deadline
                time.sleep(.01)
        if action == "publish":
            assert not Path("writes").exists()
        else:
            assert Path("writes").read_text().splitlines() == ["create"]


def test_review_guard_rollback(host):
    host.publish(review=False)
    with pytest.raises(ValueError, match="launcher"):
        host.journal.claim(host.run, "reader", guard=lambda: False)
    claim = host.journal.claim(host.run, "reader")
    with pytest.raises(ValueError, match="launcher"):
        host.journal.submit(host.run, reply(claim), guard=lambda: False)
    assert host.journal.claim(host.run, "reader") == claim
    assert host.journal.submit(host.run, reply(claim))["action"] == "passed"
    assert not host.writes


@pytest.mark.parametrize("elapsed", [1, 61])
@pytest.mark.parametrize("change", ["unchanged", "number", "node", "author", "missing"])
def test_interrupted_observer_pins_first_identity(tmp_path, trial, monkeypatch, elapsed, change):
    from karakana.campaigns.delivery.pull_request.controller import deliver
    from karakana.campaigns.delivery.readiness import evaluate

    prepare = runpy.run_path(str(Path(__file__).parents[1] / "docs/examples/pr-roster.py"))["prepare"]
    dest = dict(repo="example/karakana", branch="feat/roster", base="main", title="Repair",
                evidence="proof.md", reviewer="technical", workers=["worker"])
    spec = prepare(dest, "a" * 40, "b" * 40, trial, 100)
    local = deliver(tmp_path, spec, clock=lambda: 100)
    remote = Remote()
    remote.api("repos/example/karakana/pulls", dict(head=dest["branch"], base="main",
                                                   body=local["marker"] + " " + local["evidence"]))
    remote.pr["id"] = "PR_17"
    monkeypatch.setattr(github, "_api", remote.api)
    lookup = github.lookup
    reads = []

    def interrupt_confirmation(*args):
        if reads:
            raise KeyboardInterrupt
        reads.append(1)
        return lookup(*args)

    monkeypatch.setattr(github, "lookup", interrupt_confirmation)
    with pytest.raises(KeyboardInterrupt):
        deliver(tmp_path, spec, monitor=True, recover=True, clock=lambda: 100)
    monkeypatch.setattr(github, "lookup", lookup)
    if change == "unchanged":
        result = deliver(tmp_path, spec, monitor=True, recover=True, clock=lambda: 100 + elapsed)
        assert result["status"] == "complete" and result["independent"]["pr"] == 17
    elif change == "missing":
        remote.repo["pullRequests"] = dict(nodes=[], totalCount=0)
        plan = spec["snapshot"]
        plan["target"]["outcome"] = "other"
        plan["capacity"]["slots"] = 2
        plan["tasks"][0]["repo"] = "other"
        binding = evaluate(plan)["binding"]
        for event in plan["events"]:
            event["binding"] = binding
        with pytest.raises(ValueError, match="previous PR receipt"):
            deliver(tmp_path, spec, publish=digest(spec), recover=True, clock=lambda: 100 + elapsed)
    else:
        if change == "number":
            remote.pr["number"] = 18
        if change == "node":
            remote.pr["id"] = "PR_18"
        if change == "author":
            remote.pr["author"]["login"] = "other"
        with pytest.raises(ValueError, match="PR changed during confirmation"):
            deliver(tmp_path, spec, monitor=True, recover=True, clock=lambda: 100 + elapsed)
    assert len(remote.calls) == 1


def test_creation_receipt_must_match_lookup(host, monkeypatch):
    api = host.api

    def mismatch(endpoint, data):
        result = api(endpoint, data)
        return result if endpoint == "graphql" else dict(number=18, node_id="PR_18")

    monkeypatch.setattr(github, "_api", mismatch)
    with pytest.raises(ValueError, match="PR changed during confirmation"):
        host.publish()
    from karakana.campaigns.delivery.pull_request.controller import deliver
    with pytest.raises(ValueError, match="PR changed during confirmation"):
        deliver(host.root, host.entry["spec"], monitor=True, recover=True, clock=host.journal.clock)
    assert len(host.pulls) == 1 and not host.writes
