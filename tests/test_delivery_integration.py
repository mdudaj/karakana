"""Exercise the real publication and integration controllers with a fake GitHub boundary."""

from pathlib import Path
import runpy
import subprocess

import pytest

from karakana.campaigns.delivery.integration import controller, roster
from karakana.campaigns.delivery.integration.controller import integrate
from karakana.campaigns.delivery.preview.controller import run_preview
from karakana.campaigns.delivery.pull_request import github
from karakana.campaigns.delivery.pull_request.controller import deliver
from karakana.campaigns.delivery.pull_request.reviews import Reviews
from karakana.campaigns.delivery.recovery import Journal
from karakana.campaigns.manifest import digest
from tests.test_delivery_pr import Remote, reply


@pytest.fixture(scope="module")
def trial(tmp_path_factory):
    return run_preview(tmp_path_factory.mktemp("pilot"))


class Host:
    def __init__(self, root, trial):
        self.root = root
        self.now = 100
        self.journal = Reviews(root, clock=lambda: self.now)
        self.tip = "b" * 40
        self.trial = trial
        self.plan = dict(mode="integrate", group="roster", repo="example/karakana", base="main",
                         start=self.tip, branches=["feat/roster", "feat/audit"], review="independent",
                         checks=["skill-eval", "pr-review"], grant="squash", valid_until=3000, candidates=[])
        self.writes = []
        self.loss = None
        self.checked = []
        self.pulls = {}

    def api(self, endpoint, data):
        if endpoint != "graphql":
            number = 17 + len(self.pulls)
            transport = Remote()
            transport.api(endpoint, data)
            pr = transport.pr
            head = self.entry["spec"]["snapshot"]["target"]["head"]
            commit = pr["commits"]["nodes"][0]["commit"]
            commit.update(oid=head, tree=dict(oid=head))
            pr.update(number=number, id=f"PR_{number}", headRefOid=head, baseRefOid=self.tip,
                      mergeCommit=None, mergeable="MERGEABLE", mergeStateStatus="CLEAN", reviewRequests=dict(totalCount=0),
                      reviewThreads=dict(nodes=[], pageInfo=dict(hasNextPage=False)))
            self.pulls[number] = pr
            self.pr = pr
            return {}
        variables = data["variables"]
        if "input" in variables:
            payload = variables["input"]
            pr = self.pulls[int(payload["pullRequestId"].split("_")[1])]
            assert pr["state"] == "OPEN" and pr["headRefOid"] == payload["expectedHeadOid"]
            assert payload["mergeMethod"] == "SQUASH"
            self.writes.append(pr["number"])
            if self.loss == "before":
                raise github.Unavailable()
            sha = str(len(self.writes)) * 40
            pr.update(state="MERGED", mergeCommit=dict(
                oid=sha, message="Title\n\n" + payload["commitBody"], tree=dict(oid=pr["headRefOid"]),
                parents=dict(totalCount=1, nodes=[dict(oid=self.tip)])))
            self.tip = sha
            if self.loss == "after":
                raise KeyboardInterrupt()
            if self.loss == "response":
                raise github.Unavailable()
            return {}
        repo = dict(nameWithOwner=self.plan["repo"])
        if "number" in variables:
            repo.update(ref=dict(target=dict(oid=self.tip)), pullRequest=self.pulls[variables["number"]])
        else:
            nodes = [pr for pr in self.pulls.values() if pr["headRefName"] == variables["branch"]]
            repo.update(head=dict(target=dict(oid=self.entry["spec"]["snapshot"]["target"]["head"])),
                        base=dict(target=dict(oid=self.tip)), evidence=dict(byteSize=12),
                        pullRequests=dict(totalCount=len(nodes), nodes=nodes))
        return dict(data=dict(repository=repo))

    def publish(self, *, review=True):
        prepare = runpy.run_path(str(Path(__file__).parents[1] / "docs/examples/pr-roster.py"))["prepare"]
        index = len(self.pulls)
        dest = dict(repo=self.plan["repo"], branch=self.plan["branches"][index], base="main",
                    title="Review roster", evidence="docs/roster.md", reviewer="technical")
        if self.plan["review"] == "independent":
            dest["workers"] = ["worker"]
        spec = prepare(dest, ("a", "c")[index] * 40, self.tip, dict(self.trial, run=f"trial{index}"), self.now)
        self.entry = dict(number=17 + index, spec=spec)
        self.plan["candidates"].append(self.entry)
        result = deliver(self.root, spec, publish=digest(spec), clock=self.journal.clock)
        self.run = result["run"]
        if review:
            self.approve()

    def approve(self):
        claim = self.journal.claim(self.run, "reviewer")
        self.journal.submit(self.run, reply(claim))

    def apply(self, **kwargs):
        return integrate(self.root, self.plan, apply=digest(self.plan), clock=self.journal.clock, **kwargs)

    def journey(self, root, tree):
        self.checked.append(tree)
        return self.trial["trials"]["targeted"]


@pytest.fixture
def host(tmp_path, trial, monkeypatch):
    instance = Host(tmp_path, trial)
    monkeypatch.setattr(github, "_api", instance.api)
    monkeypatch.setattr(roster, "tree", lambda root, base, head: head)
    monkeypatch.setattr(roster, "verify", instance.journey)
    return instance


def test_two_ordered_squashes_and_one_combined_notice(host):
    host.publish()
    first = host.apply()
    assert first == dict(status="partial", merged=["1" * 40], branch="feat/audit")
    assert host.apply() == first
    host.publish(review=False)
    assert host.apply()["status"] == "delegate"
    assert host.writes == [17]
    host.approve()
    result = host.apply()
    assert result["status"] == "complete" and result["journey"]["retry"] == 11
    assert result["merged"] == ["1" * 40, "2" * 40]
    assert host.apply() == result
    assert host.checked == ["a" * 40, "c" * 40, "c" * 40]
    assert host.writes == [17, 18]
    history = host.journal.history(host.run)
    assert [e["detail"]["event"] for e in history if e["action"] == "integration"] == [
        "intent", "verified", "complete"]


def test_inspection_and_wrong_digest_never_write(host):
    host.publish()
    assert integrate(host.root, host.plan)["status"] == "local"
    with pytest.raises(ValueError):
        integrate(host.root, host.plan, apply="other")
    host.plan["mode"] = "pull-request"
    with pytest.raises(ValueError):
        host.apply()
    assert not host.writes


@pytest.mark.parametrize("loss", ["after", "response", "before"])
def test_reconcile_before_retry(host, loss):
    host.publish()
    host.loss = loss
    if loss == "before":
        for _ in range(2):
            with pytest.raises(ValueError, match="Unconfirmed"):
                host.apply()
        host.plan["group"] = "different"
        with pytest.raises(ValueError, match="another pending"):
            host.apply()
    else:
        if loss == "after":
            with pytest.raises(KeyboardInterrupt):
                host.apply()
        assert host.apply()["status"] == "partial"
        assert host.apply()["status"] == "partial"
    assert host.writes == [17]


@pytest.mark.parametrize("case", ["thread", "review", "base", "wrong-pr", "checks", "expired", "revoked",
                                  "dirty", "head", "policy", "truncated", "requested", "tree", "order"])
def test_holds_before_merge(host, case):
    host.publish()
    pr = host.pr
    if case == "thread":
        pr["reviewThreads"]["nodes"].append(dict(isResolved=False))
    elif case == "review":
        pr["reviewDecision"] = "CHANGES_REQUESTED"
    elif case == "base":
        host.tip = "c" * 40
    elif case == "wrong-pr":
        host.entry["number"] = 99
    elif case == "checks":
        host.plan["checks"].pop()
    elif case == "expired":
        host.now = 3000
    elif case == "revoked":
        Journal(host.root, clock=host.journal.clock).control(host.run, 1, dict(state="revoked", reason="stop"))
    elif case == "dirty":
        pr["mergeStateStatus"] = "DIRTY"
    elif case == "head":
        pr["headRefOid"] = "b" * 40
    elif case == "policy":
        host.plan["review"] = "human"
    elif case == "truncated":
        pr["reviewThreads"]["pageInfo"]["hasNextPage"] = True
    elif case == "requested":
        pr["reviewRequests"]["totalCount"] = 1
    elif case == "tree":
        pr["commits"]["nodes"][0]["commit"]["tree"]["oid"] = "x"
    else:
        host.plan["branches"].reverse()
    with pytest.raises(ValueError):
        host.apply()
    assert not host.writes


@pytest.mark.parametrize("case", ["tree", "parent", "message", "target"])
def test_wrong_receipt_holds_successor(host, case):
    host.publish()
    host.loss = "after"
    with pytest.raises(KeyboardInterrupt):
        host.apply()
    commit = host.pr["mergeCommit"]
    if case == "parent":
        commit["parents"]["nodes"][0]["oid"] = "a"
    elif case == "tree":
        commit["tree"]["oid"] = "f" * 40
    elif case == "message":
        commit["message"] = "Different operation"
    else:
        host.tip = "f" * 40
    with pytest.raises(ValueError):
        host.apply()
    assert host.writes == [17]


def test_failed_combined_journey_retries_only_verification(host, monkeypatch):
    host.plan["branches"].pop()
    host.publish()

    def flaky(root, tree):
        if host.writes:
            raise ValueError("Journey failed")
        return host.journey(root, tree)

    monkeypatch.setattr(roster, "verify", flaky)
    with pytest.raises(ValueError, match="Journey"):
        host.apply()
    monkeypatch.setattr(roster, "verify", host.journey)
    assert host.apply()["status"] == "complete"
    assert host.writes == [17]


def test_gate_is_rechecked_after_local_exercise(host):
    host.publish()
    checks = iter([True, False])
    with pytest.raises(ValueError, match="Authority"):
        host.apply(guard=lambda: next(checks))
    assert not host.writes


def test_single_writer(host):
    host.publish()
    with controller._lock(host.journal.path.parent / "integration.lock"):
        with pytest.raises(ValueError, match="writer"):
            host.apply()
    assert not host.writes


def test_human_policy_requires_actual_current_head_opinion(host):
    host.plan["review"] = "human"
    host.publish(review=False)
    with pytest.raises(ValueError, match="human approval"):
        host.apply()
    host.pr["reviews"]["nodes"].append(dict(author=dict(login="reviewer", __typename="User"),
                                           commit=dict(oid="a" * 40), state="APPROVED"))
    with pytest.raises(ValueError, match="designated reviewer"):
        host.apply()
    host.pr["reviews"]["nodes"][0]["author"]["login"] = "technical"
    assert host.apply()["status"] == "partial"


def test_pending_ci_waits_and_failed_ci_returns_repair(host):
    host.publish()
    check = host.pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]["nodes"][0]
    check["status"] = "IN_PROGRESS"
    assert host.apply()["status"] == "waiting"
    check.update(status="COMPLETED", conclusion="FAILURE")
    assert host.apply()["status"] == "repair"
    assert not host.writes


def test_real_combined_journey_on_git_tree(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path).decode().strip()

    git("init", "-q")
    path = tmp_path / "karakana/campaigns/delivery/preview"
    path.mkdir(parents=True)
    for name in ("roster.py", "page.html"):
        (path / name).write_bytes(roster.runner.assets()[name])
    git("add", ".")
    git("-c", "user.name=fixture", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
    head = git("rev-parse", "HEAD")
    assert roster.verify(tmp_path, roster.tree(tmp_path, head, head))["audit"] == 1


def test_reject_changed_group_and_stale_successor(host):
    host.publish()
    assert host.apply()["status"] == "partial"
    host.plan["branches"][1] = "other"
    with pytest.raises(ValueError, match="scope"):
        host.apply()
    host.plan["branches"][1] = "feat/audit"
    host.publish()
    stale = host.entry["spec"]["snapshot"]
    stale["target"]["base"] = "b" * 40
    from karakana.campaigns.delivery.readiness import evaluate
    for event in stale["events"]:
        event["binding"] = evaluate(stale)["binding"]
    with pytest.raises(ValueError, match="successor"):
        host.apply()
    assert host.writes == [17]


def test_combined_result_not_recorded_after_revocation(host, monkeypatch):
    host.plan["branches"].pop()
    host.publish()

    def withdraw(root, tree):
        if host.writes:
            Journal(root, clock=host.journal.clock).control(host.run, 1, dict(state="revoked", reason="stop"))
        return host.journey(root, tree)

    monkeypatch.setattr(roster, "verify", withdraw)
    with pytest.raises(ValueError, match="Grant changed"):
        host.apply()
    assert host.writes == [17]
    assert not any(e["detail"].get("event") == "complete" for e in host.journal.history(host.run))


@pytest.mark.parametrize("service", ["monitor", "recovery"])
def test_withdrawal_during_preflight_prevents_intent_and_squash(host, monkeypatch, service):
    host.publish()

    def withdraw(root, tree):
        ready = [x for x in host.entry["spec"]["snapshot"]["ready"] if x != service]
        Journal(root, clock=host.journal.clock).control(host.run, 1, dict(ready=ready, reason="offline"))
        return host.journey(root, tree)

    monkeypatch.setattr(roster, "verify", withdraw)
    with pytest.raises(ValueError, match="Authority"):
        host.apply()
    assert not host.writes
    assert not any(e["action"] == "integration" for e in host.journal.history(host.run))


def test_repaired_pr_requires_fresh_operation_and_review(host):
    host.publish()
    previous = host.run
    spec = host.entry["spec"]
    snapshot = spec["snapshot"]
    snapshot["target"].update(outcome="repaired", head="d" * 40)
    from karakana.campaigns.delivery.readiness import evaluate
    for event in snapshot["events"]:
        event["binding"] = evaluate(snapshot)["binding"]
    host.pr["headRefOid"] = "d" * 40
    host.pr["commits"]["nodes"][0]["commit"].update(oid="d" * 40, tree={"oid": "d" * 40})
    with pytest.raises(ValueError, match="Existing PR"):
        host.apply()
    local = deliver(host.root, spec, clock=host.journal.clock)
    host.pr["body"] = local["marker"] + " " + local["evidence"]
    assert host.apply()["status"] == "delegate"
    assert not host.writes and len(host.pulls) == 1
    observation = deliver(host.root, spec, monitor=True, clock=host.journal.clock)
    host.run = observation["run"]
    assert host.run != previous
    host.approve()
    assert host.apply()["status"] == "partial"
    assert host.writes == [17]
