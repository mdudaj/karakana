"""Independent expectations for the read-only M1 delivery pilot."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from karakana.campaigns.delivery import evaluate, replay
from karakana.cli import app


EXAMPLE = Path(__file__).parents[1] / "docs/examples/roster-readiness.json"


@pytest.fixture
def plan():
    return json.loads(EXAMPLE.read_text())


def test_default_overrides_and_order(plan):
    expected = evaluate(plan)
    assert expected["strategy"] == "adaptive"
    assert expected["selected"] == ["A", "B"]
    assert expected["ready_to_start"] and not expected["ready_unattended"]
    plan["tasks"].reverse()
    assert evaluate(dict(plan, strategy="adaptive")) == expected
    assert evaluate(dict(plan, strategy="parallel"))["selected"] == ["A", "B"]
    assert evaluate(dict(plan, strategy="sequential"))["selected"] == ["A"]
    with pytest.raises(ValueError):
        evaluate(dict(plan, strategy="fast"))


def record(plan, key, value=True, **changes):
    event = dict(seq=len(plan["events"]) + 1, binding=evaluate(plan)["binding"],
                 key=key, kind="observed", status="pass", value=value,
                 until=50, source="fixture/" + key)
    event.update(changes)
    plan["events"].append(event)
    return event


def test_blocked_parent_and_independent_task(plan):
    a, b = plan["tasks"]
    b["depends_on"] = ["A"]
    plan["tasks"].append(dict(b, id="C", repo="other", depends_on=[], resources=[]))
    a["blocked"] = "tool"
    record(plan, "task.A", kind="simulation")
    result = evaluate(plan)
    assert result["selected"] == ["C"]
    assert result["deferred"] == {"A": "blocked:tool", "B": "dependency:A"}
    del a["blocked"]
    record(plan, "task.A")
    assert evaluate(plan)["selected"] == ["B", "C"]


@pytest.mark.parametrize("field", ["repo", "resources"])
def test_exclusion(plan, field):
    a, b = plan["tasks"]
    b[field] = a[field]
    result = evaluate(plan)
    assert result["selected"] == ["A"]
    assert result["deferred"]["B"].startswith("conflict:")


def test_other_group_and_budget(plan):
    c = plan["capacity"]
    c["busy"] = [{"repo": "other", "resources": ["db1"]}]
    result = evaluate(plan)
    assert result["selected"] == ["B"] and result["remaining_slots"] == 0
    c["busy"] = []
    for k in ["budget", "shared_budget", "risk_limit"]:
        assert evaluate(dict(plan, capacity=dict(c, **{k: 2 if "budget" in k else 1})))["selected"] == ["A"]
    plan["tasks"][1]["active"] = True
    assert evaluate(dict(plan, strategy="sequential"))["selected"] == []


@pytest.mark.parametrize("fault", ["cycle", "unknown", "isolation"])
def test_invalid_dependencies(plan, fault):
    a, b = plan["tasks"]
    if fault == "cycle":
        a["depends_on"], b["depends_on"] = ["B"], ["A"]
    elif fault == "unknown":
        a["depends_on"] = ["C"]
    else:
        del a["isolated"]
    result = evaluate(plan)
    assert result["selected"] == ([] if fault == "cycle" else ["B"])
    assert "A" in result["deferred"] and not result["ready_unattended"]


# The oracle deliberately does not import production proof lists.
PREVIEW = ["clean-start", "launch", "recovery", "persistence"]
PR = PREVIEW + ["pr", "ci.tests"]
INTEGRATE = PR + ["review", "merge", "assembled"]
MODES = {
    "explore": ["sources", "decision", "alternatives", "limits"],
    "preview": PREVIEW,
    "pull-request": PR,
    "integrate": INTEGRATE,
    "release": INTEGRATE + ["deployed", "health", "recovery-drill"],
}
SCOPES = {"feature": [], "capability": ["handoff", "denial"],
          "system": ["handoff", "denial", "installation", "restore", "load"]}


def proved(plan, mode="integrate", scope="capability"):
    plan["target"].update(mode=mode, scope=scope)
    plan["grants"] = ["explore", "preview", "publish", "merge", "release"]
    plan["ready"].append("rollout")
    if mode == "explore":
        plan["journeys"] = {"proof-plan": True}
    keys = ["task.A", "task.B"] + MODES[mode]
    if mode != "explore":
        keys += SCOPES[scope]
    for key in keys:
        record(plan, key)
    for name, value in plan["journeys"].items():
        record(plan, "journey." + name, value)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("state", ["complete", "missing", "expired", "interrupted"])
def test_matrix(plan, mode, scope, state):
    proved(plan, mode, scope)
    last = plan["events"][-1]
    if state == "missing":
        plan["events"].pop()
    elif state == "expired":
        last["until"] = plan["now"]
    elif state == "interrupted":
        last["status"] = "uncertain"
    original = deepcopy(plan)
    result = evaluate(plan)
    assert plan == original
    assert result == replay(plan) == replay(plan)
    assert result["ready_to_finish"] == (state == "complete")
    assert result["selected"] == []
    assert result["effects"] == []
    assert result["next"] == {"complete": "complete", "missing": "verify",
                              "expired": "verify", "interrupted": "reconcile"}[state]
    assert result["proof"][last["key"]]["status"] == (
        "pass" if state == "complete" else "uncertain" if state == "interrupted" else state
    )
    if state != "complete":
        assert last["key"] in result["wake_on"]


def without(plan, *keys):
    plan["events"] = [e for e in plan["events"] if e["key"] not in keys]


@pytest.mark.parametrize("first", ["review", "ci.tests"])
def test_merge_only_after_both_once(plan, first):
    proved(plan)
    without(plan, "merge", "assembled", "review", "ci.tests")
    order = [first, "review" if first != "review" else "ci.tests"]
    for n, key in enumerate(order):
        plan["events"].append(dict(seq=100+n, binding=evaluate(plan)["binding"], key=key,
                                   value=True, kind="observed", source="github", status="pass", until=90))
        plan["events"].append(plan["events"][-1].copy())
        result = replay(plan)
        assert result["next"] == ("merge" if n else "wait")
        assert result["ready_unattended"] == (n == 1 or first == "review")
    assert result["wake_on"] == ["merge"] and not result["checkpoints"]
    plan["target"]["base"] = "new-main"
    moved = evaluate(plan)
    assert moved["binding"] != result["binding"]
    assert moved["proof"]["review"]["status"] == "stale"
    assert moved["next"] != "merge" and "merge" in plan["grants"]


def test_finish_line_and_authority_are_independent(plan):
    plan["grants"].remove("merge")
    result = evaluate(plan)
    assert result["selected"] and not result["ready_unattended"]
    assert result["holds"] == {"integration": "merge-grant"}
    assert result["target"]["mode"] == "integrate"
    proved(plan)
    plan["grants"].remove("merge")
    assert evaluate(plan)["next"] == "hold"
    plan["grants"].append("merge")
    plan["checks"] = []
    plan["events"] = []
    assert "publication" in evaluate(plan)["holds"]


@pytest.mark.parametrize("field,value", [("state", "revoked"), ("state", "cancelled"),
                                          ("state", "paused"), ("valid_until", 10)])
def test_no_authority_no_work(plan, field, value):
    plan[field] = value
    result = replay(plan)
    assert result["next"] == "hold" and result["selected"] == []
    assert not any(result[name] for name in ["ready_to_start", "ready_unattended", "ready_to_finish"])


@pytest.mark.parametrize("effect", ["pr", "merge", "deployed"])
def test_interrupted_effect_is_never_repeated(plan, effect):
    proved(plan, "release")
    event = next(e for e in plan["events"] if e["key"] == effect)
    event["status"] = "uncertain"
    assert replay(plan)["next"] == "reconcile"
    record(plan, effect)
    # Downstream receipts predate reconciliation and need fresh observations.
    assert replay(plan)["next"] == "reconcile"
    effects = ["pr", "merge", "assembled", "deployed", "health"]
    for key in effects[effects.index(effect) + 1:]:
        record(plan, key)
    assert replay(plan)["next"] == "complete"
    record(plan, "health", status="fail")
    assert evaluate(plan)["next"] == "stop-rollout"


def test_immutable_build_path(plan):
    plan["target"].update(mode="release", build="image-9")
    plan["grants"] = ["preview", "release"]
    plan["ready"].append("rollout")
    for key in PREVIEW + SCOPES["capability"] + ["task.A", "task.B"]:
        record(plan, key)
    for key, value in plan["journeys"].items():
        record(plan, "journey." + key, value)
    record(plan, "integrated-build", "other")
    assert evaluate(plan)["next"] != "release"
    record(plan, "integrated-build", "image-9")
    assert evaluate(plan)["next"] == "release"


@pytest.mark.parametrize("bad", [dict(kind="simulation"), dict(kind="claim"),
                                 dict(value="success"), dict(value=12), dict(value=True)])
def test_grade_observation_then_repair(plan, bad):
    proved(plan)
    plan["events"][-1].update(bad)
    assert not evaluate(plan)["ready_to_finish"]
    record(plan, "journey.restart", 11)
    assert replay(plan)["ready_to_finish"]
    plan["events"].append(dict(plan["events"][-1], status="fail"))
    with pytest.raises(ValueError, match="Conflicting"):
        replay(plan)


def test_context_isolation_and_mandatory_overflow(plan):
    ctx = plan["context"]
    original = evaluate(plan)
    policy, guide = ctx["sections"]
    ctx["sections"] += [dict(guide, id="foreign", project="other"),
                        dict(guide, id="restricted", allowed=False)]
    assert evaluate(plan) == original
    ctx["sections"].extend([dict(guide, id="inactive", active=False), dict(guide, id="other", tags=[])])
    ctx["limit"] = 299
    result = evaluate(plan)
    assert result["next"] == "hold"
    assert list(result["context"]["selected"]) == ["policy"]
    assert result["context"]["omitted"] == {"inactive": "inactive", "import-guide": "limit", "other": "unrelated"}
    ctx["limit"] = 300
    assert evaluate(plan)["selected"] == ["A", "B"]
    policy["allowed"] = False
    assert evaluate(plan)["context"]["missing"] == ["policy"]
    assert not evaluate(plan)["selected"]


def test_cli_read_only_and_comparison(plan, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    for command in ("readiness", "explain", "replay"):
        result = runner.invoke(app, ["delivery", command, str(EXAMPLE), "--json"])
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout) == evaluate(plan)
        text = runner.invoke(app, ["delivery", command, str(EXAMPLE)])
        assert "adaptive" in text.stdout and "A, B" in text.stdout and "human-review" in text.stdout
    assert not list(tmp_path.iterdir())
    expected = tmp_path / "expected.json"
    args = ["delivery", "replay", str(EXAMPLE), "--expect", str(expected)]
    expected.write_text(json.dumps(evaluate(plan)))
    assert runner.invoke(app, args).exit_code == 0
    expected.write_text("{}")
    assert runner.invoke(app, args).exit_code == 2
    for raw in ('{"now": 1, "now": 2}', "null", "bad input", json.dumps(dict(plan, strategy=None))):
        expected.write_text(raw)
        result = runner.invoke(app, ["delivery", "readiness", str(expected)])
        assert result.exit_code == 2 and "Invalid delivery input" in result.output


def test_stop_repeated_repairs_and_ignore_foreign_evidence(plan):
    record(plan, "task.A", status="fail")
    plan["repairs_left"] = 0
    assert evaluate(plan)["deferred"] == {"A": "repair-budget"}
    plan["repairs_left"] = 1
    assert evaluate(plan)["selected"] == ["A", "B"]
    record(plan, "task.A")
    before = evaluate(plan)
    record(plan, "task.A", binding="another-project", source="private", value="private")
    assert evaluate(plan) == before
    record(plan, "task.B", binding="another-project", source="private", value="private")
    assert "private" not in json.dumps(evaluate(plan))


def test_invalid_history_and_changed_mandatory_input(plan):
    proved(plan)
    merge = next(e for e in plan["events"] if e["key"] == "merge")
    merge["seq"] = 0
    assert evaluate(plan)["next"] == "reconcile"
    plan["context"]["sections"][0]["revision"] = "updated"
    assert evaluate(plan)["proof"]["review"]["status"] == "stale"
    plan["capacity"]["budget"] = 0
    result = evaluate(plan)
    assert not result["selected"] and not result["ready_unattended"]


def test_wait_then_continue_on_cloud_and_human_review(plan):
    plan["target"]["mode"] = "preview"
    plan["tasks"][0]["location"] = "local"
    assert evaluate(plan)["checkpoints"] == ["attended"]
    plan["tasks"][0]["location"] = "cloud"
    plan["ready"].remove("cloud")
    assert not evaluate(plan)["selected"]
    plan["ready"].append("cloud")
    assert evaluate(plan)["ready_unattended"]
    plan["context"]["sections"] = plan["context"]["sections"][:1]
    assert evaluate(plan)["ready_unattended"]


def test_lost_receipt_before_publish_and_after_delivery(plan):
    proved(plan, "pull-request")
    without(plan, "pr", "ci.tests")
    assert replay(plan)["next"] == "publish"
    record(plan, "pr", status="uncertain", seq=100)
    assert replay(plan)["next"] == "reconcile"
    record(plan, "pr", seq=101)
    assert replay(plan)["next"] == "wait"
    record(plan, "ci.tests", seq=102)
    assert replay(plan)["next"] == "complete"


def test_approved_merge_waits_for_other_group_and_capacity(plan):
    proved(plan)
    without(plan, "merge", "assembled")
    assert evaluate(plan)["next"] == "merge"
    plan["capacity"]["busy"] = [{"repo": "other", "resources": ["integration"]}]
    result = evaluate(plan)
    assert result["next"] == "hold" and result["wake_on"] == ["conflict:shared:integration"]
    plan["capacity"]["slots"] = 1
    assert evaluate(plan)["wake_on"] == ["capacity"]


def test_child_receipt_must_follow_parent(plan):
    plan["tasks"][1]["depends_on"] = ["A"]
    record(plan, "task.B")
    record(plan, "task.A")
    assert evaluate(plan)["next"] == "reconcile"
    record(plan, "task.B")
    assert evaluate(plan)["next"] == "verify"
