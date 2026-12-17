"""Exercise the foreground host protocol and observed mode boundaries without network access."""

from contextlib import contextmanager
import json
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
import time

import pytest

from karakana.campaigns.delivery import orchestration
from karakana.campaigns.delivery.preview import runner
from karakana.campaigns.delivery.recovery import Journal
from tests.test_delivery import plan as snapshot, proved
from tests.test_delivery_release import plan as exercise
from tests.test_integration_recovery import command, host, interrupt, reply, trial, workspace


def preview():
    return dict(version=1, outcome="demo", mode="preview", capabilities=["roster", "offline-handoff"],
                grants=["preview"], valid_until=int(time.time()) + 900)


def inspect(plan):
    Path("outcome").write_text(json.dumps(plan))
    return command("run", "outcome", "--json")


def apply(approval, code=0):
    return command("run", "outcome", "--apply", approval, "--watch", "0", "--json", code=code)


@pytest.fixture
def candidate(workspace):
    for path in Path(runner.__file__).parent.glob("*.py"):
        (Path("karakana/campaigns/delivery/preview") / path.name).write_bytes(path.read_bytes())
    spec = json.loads(Path("spec").read_text())
    target = spec["snapshot"]["target"]
    return dict(preview(), capabilities=["roster"], mode="integrate", grants=["preview", "publish", "merge"],
                head=target["head"], base=target["base"], destination=spec["destination"],
                review="independent", checks=["skill-eval", "pr-review"])


def submit(run, actor, verdict="pass"):
    ticket = command("review", "claim", run, actor)
    Path("reply").write_text(json.dumps(reply(ticket, verdict)))
    return command("review", "submit", run, "reply")


def test_live_handoff(candidate):
    approval = inspect(candidate)["approval"]
    assert not Path(".karakana").exists() and not Path("writes").exists()
    # A separate foreground CLI must surface the request before returning its final result.
    boot = """import sys
sys.path.insert(0, sys.argv.pop(1))
from karakana.campaigns.delivery.commands import app
app()
"""
    package = str(Path(runner.__file__).resolve().parents[4])
    args = [sys.executable, "-I", "-c", boot, package, "run", "outcome", "--apply", approval, "--watch", "30", "--json"]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            assert select.select([child.stderr], [], [], 20)[0]
            event = json.loads(child.stderr.readline())
            assert event["event"] == "delegate" and event["independent"]["head"] == candidate["head"]
            assert "worker" in event["independent"]["excluded"] and child.poll() is None
            assert submit(event["run"], "reader")["action"] == "passed"
            out, err = child.communicate(timeout=25)
            assert child.returncode == 0 and not err, err
        finally:
            if child.poll() is None:
                child.kill()
    result = json.loads(out)
    assert result["merged"] == ["d" * 40] and result["journey"]["audit"] == 1
    assert result["notice"] and result == apply(approval)
    assert Path("writes").read_text().splitlines() == ["create", "squash"]


def test_pr_stops_after_review(candidate):
    candidate.update(mode="pull-request", grants=["preview", "publish"])
    approval = inspect(candidate)["approval"]
    first = apply(approval, 3)
    assert first["status"] == "delegate" and "notice" not in first
    assert "different independent" in command("review", "claim", first["run"], "worker", code=2)
    submit(first["run"], "reader", "unavailable")
    assert apply(approval, 3)["independent"]["attempts"] == ["reader"]
    submit(first["run"], "second")
    complete = apply(approval)
    assert complete["status"] == "complete" and complete["notice"] and apply(approval) == complete
    assert Path("writes").read_text().splitlines() == ["create"]
    assert "Outcome changed" in apply(inspect(dict(candidate, strategy="parallel"))["approval"], 2)
    assert inspect(candidate)["approval"] == approval
    with sqlite3.connect(Journal(Path.cwd()).path) as db:
        db.execute("UPDATE outcomes SET state='{}'")
    assert "Outcome changed" in apply(approval, 2)


def test_human_gate(candidate):
    candidate["review"] = "human"
    del candidate["destination"]["workers"]
    approval = inspect(candidate)["approval"]
    assert "human approval" in apply(approval, 2)
    assert Path("writes").read_text().splitlines() == ["create"]
    pr = json.loads(Path("provider").read_text())
    pr["reviews"]["nodes"].append(dict(author=dict(login="technical", __typename="User"),
                                       commit=dict(oid=candidate["head"]), state="APPROVED"))
    Path("provider").write_text(json.dumps(pr))
    assert apply(approval)["merged"] == ["d" * 40]


@pytest.mark.parametrize("fault", ["github.create", "remote.squash"])
def test_resume_effect(candidate, monkeypatch, fault):
    interrupt(monkeypatch, fault)
    approval = inspect(candidate)["approval"]
    run = apply(approval, 3)["run"]
    submit(run, "independent")
    assert apply(approval)["status"] == "complete" and Path("lost-" + fault).exists()
    assert Path("writes").read_text().splitlines() == ["create", "squash"]


def test_blocker(candidate):
    approval = inspect(candidate)["approval"]
    run = apply(approval, 3)["run"]
    submit(run, "technical", "repair")
    assert apply(approval, 3)["status"] == "repair"
    assert Path("writes").read_text().splitlines() == ["create"]


@pytest.mark.parametrize("field,value", [
    ("mode", "pull-request"), ("grants", ["preview", "publish"]), ("checks", ["skill-eval"]),
    ("review", "human"), ("capabilities", ["offline-handoff"]), ("head", "--help"), ("command", "deploy"),
])
def test_invalid_scope(candidate, field, value):
    Path("outcome").write_text(json.dumps(dict(candidate, **{field: value})))
    assert "held" in command("run", "outcome", code=2)
    assert not Path("writes").exists() and not Path(".karakana").exists()


@pytest.mark.parametrize("strategy", [None, "parallel", "sequential"])
def test_paired_preview(tmp_path, monkeypatch, strategy):
    monkeypatch.chdir(tmp_path)
    plan = preview()
    if strategy:
        plan["strategy"] = strategy
    info = inspect(plan)
    assert info["strategy"] == (strategy or "adaptive") and not Path(".karakana").exists()
    assert "exact approved" in apply("bad", 2) and not Path(".karakana").exists()
    first = apply(info["approval"])
    assert first["notice"] and first == apply(info["approval"])
    assert set(first["previews"]) == set(plan["capabilities"])
    assert all(item["parallelism"] == 1 and item["ready_to_finish"] for item in first["previews"].values())
    journal = Journal(tmp_path)
    journal.control(first["previews"]["roster"]["run"], 1, dict(state="revoked", reason="withdrawn"))
    assert "held" in apply(info["approval"], 2)


def test_explore(tmp_path, monkeypatch, snapshot):
    monkeypatch.chdir(tmp_path)
    proved(snapshot, "explore")
    snapshot.update(valid_until=int(time.time()) + 500, grants=["explore"])
    for event in snapshot["events"]:
        event["until"] = snapshot["valid_until"]
    plan = dict(mode="explore", snapshot=snapshot)
    assert apply(inspect(plan)["approval"])["status"] == "complete"
    snapshot["events"].pop()
    assert apply(inspect(plan)["approval"], 3)["status"] == "hold"
    assert not Path(".karakana").exists()


def test_qualification(host, exercise, monkeypatch):
    approval = orchestration.inspect(host.root, exercise)["approval"]
    result = orchestration.advance(host.root, exercise, approval, lambda: True)
    assert result["status"] == "qualified" and result["notice"]
    controller = orchestration.release
    monkeypatch.setattr(time, "time", lambda: exercise["valid_until"] - 1)
    monkeypatch.setattr(orchestration, "release", lambda *a, **kw: controller(*a, **kw, clock=time.time))
    assert result == orchestration.advance(host.root, exercise, approval, lambda: True)


def test_ci_and_preview_withdrawal(candidate):
    path = Path("provider")
    pr = json.loads(path.read_text())
    commit = pr["commits"]["nodes"][0]["commit"]
    checks = commit.pop("statusCheckRollup")
    commit["statusCheckRollup"] = None
    path.write_text(json.dumps(pr))
    approval = inspect(candidate)["approval"]
    first = apply(approval, 3)
    assert first["status"] == "delegate" and set(first["checks"].values()) == {"missing"}
    submit(first["run"], "reader")
    assert apply(approval, 3)["status"] == "waiting"
    pr = json.loads(path.read_text())
    pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"] = checks
    path.write_text(json.dumps(pr))
    journal = Journal(Path.cwd())
    with journal.transaction() as (db, now):
        run, = db.execute("SELECT id FROM runs WHERE id<>?", (first["run"],)).fetchone()
    journal.control(run, 1, dict(state="revoked", reason="withdrawn"))
    assert "Preview" in apply(approval, 2)
    assert Path("writes").read_text().splitlines() == ["create"]


def test_expired_or_replaced_plan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = preview()
    approval = inspect(old)["approval"]
    expired = inspect(dict(old, valid_until=1))
    assert "exact approved" in apply(approval, 2)
    assert "expired" in apply(expired["approval"], 2)
    assert not Path(".karakana").exists()


@pytest.mark.parametrize("effect", ["create", "squash"])
def test_withdrawal_during_final_read(candidate, monkeypatch, effect):
    approval = inspect(candidate)["approval"]
    if effect == "squash":
        submit(apply(approval, 3)["run"], "reader")
    original = orchestration._evidence
    path = Path("outcome")

    @contextmanager
    def withdraw(store, spec):
        with original(store, spec) as reader:
            with sqlite3.connect(store.path) as db:
                if effect == "create":
                    pending = db.execute("SELECT 1 FROM attempts WHERE name='pr' AND phase='started'")
                else:
                    pending = db.execute("SELECT 1 FROM history WHERE action='integration'")
                if pending.fetchone():
                    path.unlink()
            yield reader

    fenced = []

    def read_plan():
        if not path.exists():
            # A grant change cannot commit between reading the evidence and
            # admitting the write. Probe another connection without waiting.
            with sqlite3.connect(Journal(Path.cwd()).path, timeout=0) as db:
                with pytest.raises(sqlite3.OperationalError, match="locked"):
                    db.execute("BEGIN EXCLUSIVE")
            fenced.append(True)
        return path.exists()

    monkeypatch.setattr(orchestration, "_evidence", withdraw)
    with pytest.raises(ValueError, match="launcher stopped"):
        orchestration.advance(Path.cwd(), candidate, approval, read_plan)
    assert fenced
    assert not path.exists()
    assert (Path("writes").read_text().splitlines() if Path("writes").exists() else []) == (
        ["create"] if effect == "squash" else [])


def test_release_withdrawal_is_terminal(host, exercise, monkeypatch):
    from karakana.campaigns.delivery.continuation import _execute
    from karakana.campaigns.manifest import digest
    import os

    approval = orchestration.inspect(host.root, exercise)["approval"]
    path = host.root / "release.json"
    original = runner.inspect_database
    visits = []

    def withdraw(root, expected):
        visits.append(root.name)
        path.unlink(missing_ok=True)
        return original(root, expected)

    def invoke():
        path.write_text(json.dumps(exercise))
        return _execute(host.root, "outcome", path, digest(exercise), approval, 0, None, None, os.getppid())

    monkeypatch.setattr(runner, "inspect_database", withdraw)
    stopped = invoke()
    assert stopped["status"] == "stopped" and stopped["stage"] == "authority"
    assert invoke() == stopped and set(visits) == {"baseline"}


def test_publication_revoked_after_intent(candidate, monkeypatch):
    approval = inspect(candidate)["approval"]
    original = orchestration.inspect
    journal = Journal(Path.cwd())

    def withdraw(root, plan):
        info = original(root, plan)
        if journal.path.exists():
            with sqlite3.connect(journal.path) as db:
                row = db.execute("SELECT run FROM attempts WHERE name='pr' AND phase='started'").fetchone()
            if row:
                journal.control(row[0], 1, dict(state="revoked", reason="withdrawn"))
        return info

    monkeypatch.setattr(orchestration, "inspect", withdraw)
    with pytest.raises(ValueError, match="Publication authority changed"):
        orchestration.advance(Path.cwd(), candidate, approval, lambda: True)
    assert not Path("writes").exists()


@pytest.mark.parametrize("mode", ["preview", "pull-request", "integrate"])
def test_final_withdrawal(candidate, monkeypatch, mode):
    candidate["mode"] = mode
    if mode == "preview":
        candidate = dict(preview(), capabilities=["roster"])
    elif mode == "pull-request":
        candidate["grants"].remove("merge")
    approval = inspect(candidate)["approval"]
    if mode == "preview":
        run = apply(approval)["previews"]["roster"]["run"]
    else:
        run = apply(approval, 3)["run"]
        submit(run, "reader")
    original = orchestration._complete

    def withdraw(store, *args):
        Journal(Path.cwd()).control(run, 1, dict(state="revoked", reason="withdrawn"))
        return original(store, *args)

    monkeypatch.setattr(orchestration, "_complete", withdraw)
    with pytest.raises(ValueError, match="authority"):
        orchestration.advance(Path.cwd(), candidate, approval, lambda: True)


@pytest.mark.parametrize("mode", ["pull-request", "integrate"])
def test_concurrent_refresh(candidate, monkeypatch, mode):
    candidate["mode"] = mode
    if mode == "pull-request":
        candidate["grants"].remove("merge")
    approval = inspect(candidate)["approval"]
    submit(apply(approval, 3)["run"], "reader")
    original = orchestration._evidence
    refreshed = []

    def refresh(store, spec):
        with sqlite3.connect(store.path) as db:
            intent = db.execute("SELECT 1 FROM history WHERE action='integration'").fetchone()
        if intent and not refreshed:
            refreshed.append(True)
            orchestration.deliver(Path.cwd(), spec, monitor=True)
        return original(store, spec)

    original_complete = orchestration._complete

    def regress(store, info, result, current):
        with sqlite3.connect(store.path) as db:
            spec = json.loads(db.execute("SELECT state FROM outcomes").fetchone()[0])["spec"]
        path = Path("provider")
        pr = json.loads(path.read_text())
        rollup = pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
        rollup["contexts"]["nodes"][0]["conclusion"] = "FAILURE"
        path.write_text(json.dumps(pr))
        assert orchestration.deliver(Path.cwd(), spec, monitor=True)["status"] == "repair"
        refreshed.append(True)
        return original_complete(store, info, result, current)

    monkeypatch.setattr(orchestration, "_evidence", refresh)
    monkeypatch.setattr(orchestration, "_complete", regress)
    with pytest.raises(ValueError, match="publisher is active|superseded completion"):
        orchestration.advance(Path.cwd(), candidate, approval, lambda: True)
    assert refreshed and Path("writes").read_text().splitlines() == ["create"]


def test_ci_expiry_during_dispatch(host):
    host.publish()
    visits = []

    def advance_clock():
        visits.append(host.now)
        if len(visits) == 3:
            host.now += 121
        return True

    with pytest.raises(ValueError, match="evidence expired after intent"):
        host.apply(guard=advance_clock)
    assert not host.writes


def test_superseded_proof_does_not_expire_integration(host, monkeypatch):
    from karakana.campaigns.delivery.pull_request import specification
    original = specification.prepare

    def prepare(*args):
        spec = original(*args)
        events = spec["snapshot"]["events"]
        events.insert(0, dict(events[0], seq=0, until=host.now - 1))
        return spec

    monkeypatch.setattr(specification, "prepare", prepare)
    host.publish()
    assert host.apply()["status"] == "partial" and host.writes == [17]


@pytest.mark.parametrize("policy", ["independent", "human"])
def test_superseded_review(candidate, monkeypatch, policy):
    candidate.update(mode="pull-request", grants=["preview", "publish"], review=policy)
    path = Path("provider")
    if policy == "human":
        del candidate["destination"]["workers"]
        pr = json.loads(path.read_text())
        pr["reviews"]["nodes"].append(dict(author=dict(login="technical", __typename="User"),
                                           commit=dict(oid=candidate["head"]), state="APPROVED"))
        path.write_text(json.dumps(pr))
    approval = inspect(candidate)["approval"]
    if policy == "independent":
        submit(apply(approval, 3)["run"], "reader")
    deliver = orchestration.deliver
    lookup = orchestration.github.lookup
    observed = []

    def monitor(root, spec, **options):
        report = deliver(root, spec, **options)

        def race(*args):
            earlier = lookup(*args)
            monkeypatch.setattr(orchestration.github, "lookup", lookup)
            pr = json.loads(path.read_text())
            pr["reviewDecision"] = "CHANGES_REQUESTED"
            path.write_text(json.dumps(pr))
            newer = deliver(root, spec, monitor=True)
            assert newer["checks"] == report["checks"]
            observed.append(newer["review"])
            return earlier

        monkeypatch.setattr(orchestration.github, "lookup", race)
        return report

    monkeypatch.setattr(orchestration, "deliver", monitor)
    with pytest.raises(ValueError, match="Publication changed at review gate"):
        orchestration.advance(Path.cwd(), candidate, approval, lambda: True)
    assert observed == ["changes-requested"] and Path("writes").read_text().splitlines() == ["create"]
    with Journal(Path.cwd()).transaction() as (db, now):
        assert "notice" not in json.loads(db.execute("SELECT state FROM outcomes").fetchone()[0])


@pytest.mark.parametrize("effect", ["create", "squash"])
@pytest.mark.parametrize("record", ["publication", "outcome"])
def test_missing_dispatch_evidence(candidate, monkeypatch, effect, record):
    approval = inspect(candidate)["approval"]
    if effect == "squash":
        submit(apply(approval, 3)["run"], "reader")
    original = orchestration.inspect
    journal = Journal(Path.cwd())

    def damage(root, plan):
        info = original(root, plan)
        if journal.path.exists():
            with sqlite3.connect(journal.path) as db:
                if effect == "create":
                    pending = db.execute("SELECT run FROM attempts WHERE name='pr' AND phase='started'")
                else:
                    pending = db.execute("SELECT run FROM history WHERE action='integration'")
                row = pending.fetchone()
                if row and record == "publication":
                    db.execute("DELETE FROM runs WHERE id=?", (row[0],))
                elif row:
                    db.execute("DELETE FROM outcomes")
        return info

    monkeypatch.setattr(orchestration, "inspect", damage)
    with pytest.raises(ValueError, match="Unknown run|outcome evidence"):
        orchestration.advance(Path.cwd(), candidate, approval, lambda: True)
    assert (Path("writes").read_text().splitlines() if Path("writes").exists() else []) == (
        ["create"] if effect == "squash" else [])
