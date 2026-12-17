"""Journal one publication, then refresh the entire required check set together."""

import re
import time
from uuid import uuid4

from karakana.safety.codex import detect_secret_like_content
from karakana.traces.schemas import redact_value

from ...manifest import digest, packed
from ..contract import _fields, _name, _names, _require
from ..journal import expire, load, log, operation_id
from ..readiness import evaluate
from ..recovery import Journal, _advance
from . import github, reviews


def inspect(spec, now):
    """The trusted controller issues a scoped M1 snapshot after verifying the candidate."""
    _fields(spec, "destination snapshot")
    dest, plan = spec["destination"], spec["snapshot"]
    _fields(dest, "repo branch base evidence reviewer title", "workers")
    _name(dest["repo"], re.compile(r"[\w-]+/[\w-][\w.-]*", re.ASCII))
    for key in ("branch", "base", "evidence"):
        _name(dest[key], re.compile(r"[\w-][\w./-]{0,199}", re.ASCII))
        _require(all(part and not part.startswith(".") and not part.endswith((".", ".lock"))
                     for part in dest[key].split("/")) and ".." not in dest[key], "Invalid ref or path")
    _require(dest["branch"] != dest["base"], "Use a separate task branch")
    _name(dest["reviewer"])
    _name(dest["title"], re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.:()_-]{1,119}"))
    _require(redact_value(dest) == dest and not detect_secret_like_content(packed(dest)), "Sensitive destination")
    _require(isinstance(plan, dict), "Expected a delivery snapshot")
    evaluate(plan)
    if plan["review"] == "automated":
        _names(dest.get("workers"))
        _require(dest["workers"], "Name the implementing workers before delegating review")
    report = evaluate(dict(plan, now=now))
    target = plan["target"]
    for key in ("head", "base"):
        _name(target[key], re.compile("[0-9a-f]{40}"))
    _require(target["head"] != target["base"] and target["policy"] == digest(dest),
             "Bind distinct revisions and the exact destination to the policy")
    _require(target["mode"] == "pull-request" and set(plan["grants"]) == {"preview", "publish"}
             and "monitor" in plan["ready"] and "recovery" in plan["ready"],
             "Expected a monitored PR-only grant with a review path")
    _require(plan["now"] <= now and report["next"] == "publish"
             and all(event["kind"] == "observed" and event["binding"] == report["binding"]
                     and event["key"] not in ("pr", "review") and not event["key"].startswith("ci.")
                     for event in plan["events"]), "Supply current verified Preview evidence only")
    _require(len(plan["events"]) + len(plan["checks"]) + 1 <= 4096, "Reserve space for PR and CI evidence")
    return dict(binding=report["binding"], approval=digest(spec), destination=dest, target=target, checks=plan["checks"],
                evidence=github.evidence_url(dest, target), valid_until=plan["valid_until"])


class Publication(Journal):
    def refresh(self, run, seal, poll, *, pr=None, checks=None, review=None, destination=None, author=None):
        """Fence older polls. No partially refreshed mixture of yesterday's and today's CI."""
        with self.transaction() as (db, now):
            expire(db, now)
            state = load(db, run, now)
            plan = state["plan"]
            report = evaluate(plan)
            _require(report["binding"] == seal and not report["holds"]
                     and {"monitor", "recovery"} <= set(plan["ready"]),
                     "Delivery scope or authority changed. Inspect recovery status.")
            independent = None
            if pr is None:
                state["poll"] = poll
                state["pr_confirmed"] = False
            else:
                _require(state["poll"] == poll, "Superseded by a newer monitor")
                _require(report["proof"]["pr"].get("source") == f"github/pr/{pr}",
                         "PR number changed. Inspect the publication receipt.")
            # Keep all transitions in history, but only the latest CI batch in the projection.
            plan["events"] = [e for e in plan["events"] if not e["key"].startswith("ci.")]
            if pr is not None:
                seq = max(e["seq"] for e in plan["events"])
                for offset, (name, status) in enumerate(checks.items(), 1):
                    plan["events"].append(dict(seq=seq + offset, binding=seal, key="ci." + name,
                                               kind="observed", source=f"github/pr/{pr}/{name}",
                                               status="pending" if status == "missing" else status,
                                               value=status == "pass", until=min(now + 120, plan["valid_until"])))
                observation = dict(pr=pr, checks=checks, review=review, binding=seal)
                if state.get("github") != observation:
                    log(db, run, now, "github", **observation)
                    state["github"] = observation
                state["pr_confirmed"] = True
                independent = reviews.enqueue(db, run, now, state, destination, author)
            result = _advance(db, run, state)
            if independent:
                result["independent"] = independent
            return result


def _poll(journal, run, info, publish, provider):
    dest, target, seal = info["destination"], info["target"], info["binding"]
    poll = uuid4().hex
    report = journal.refresh(run, seal, poll)
    operation = operation_id(run, seal, "pr")
    pr = provider.lookup(dest, target, operation)
    if not pr and not report["outstanding"] and report["queue"] == ["pr"] and publish:
        ticket = journal.claim(run, "github-publisher", lease=60)
        _require(ticket["operation"] == operation, "Publication scope changed")
        journal.begin(run, ticket["attempt"])
        try:
            provider.create(dest, target, operation)
        except github.Unavailable:
            # No retry here. A successful create can lose its acknowledgement.
            pass
        pr = provider.lookup(dest, target, operation)
        if not pr:
            raise github.Unavailable("Unconfirmed publication. Resume with --monitor and the same input.")
        journal.finish(run, ticket["attempt"], f"github/pr/{pr['number']}")
    elif pr and not report["outstanding"] and report["queue"] == ["pr"] and not publish:
        # A host may have repaired an existing PR and linked the fresh operation.
        # Confirm it under an owned read-only attempt. Never transfer the old review.
        ticket = journal.claim(run, "github-observer", lease=60)
        _require(ticket["operation"] == operation, "Observation scope changed")
        journal.begin(run, ticket["attempt"])
        confirmed = provider.lookup(dest, target, operation)
        _require(confirmed and confirmed["number"] == pr["number"], "PR changed during confirmation")
        pr = confirmed
        journal.finish(run, ticket["attempt"], f"github/pr/{pr['number']}")
    elif report["outstanding"]:
        attempt, = report["outstanding"]
        if attempt["phase"] == "unknown" and attempt["operation"] == operation and pr:
            journal.reconcile(run, attempt["attempt"], "confirmed", f"github/pr/{pr['number']}")
        elif attempt["phase"] in ("started", "claimed"):
            return dict(status="waiting", reason="Publication lease active", run=run)
    _require(pr, "No confirmed PR. Inspect the branch and recovery journal before any new write.")
    checks = github.checks(pr, info["checks"])
    review = github.review(pr)
    author = pr["author"]["login"] if pr["author"] else None
    if "workers" in dest:
        _require(author, "Verify the PR author before delegating review")
    report = journal.refresh(run, seal, poll, pr=pr["number"], checks=checks, review=review,
                             destination=dest, author=author)
    if report["ready_to_finish"]:
        status = "complete"
    elif "fail" in checks.values():
        status = "repair"
    else:
        _require(report["next"] == "wait", "Evidence expired or held. Inspect recovery status.")
        status = "waiting"
    return dict(status=status, run=run, url=f"https://github.com/{dest['repo']}/pull/{pr['number']}",
                checks=checks, review=review, notice=report["notice"],
                independent=report.get("independent"))


def deliver(root, spec, *, publish=None, monitor=False, watch=0, provider=github, clock=time.time):
    info = inspect(spec, int(clock()))
    if not monitor and publish is None:
        _require(not watch, "Choose --monitor or --publish before watching")
        run = digest([info["target"]["project"], info["target"]["outcome"]])[:24]
        return dict(status="local", marker=github.marker(operation_id(run, info["binding"], "pr")), **info)
    _require(publish is None or (not monitor and publish == info["approval"]),
             "Use --monitor alone or --publish with the inspected binding")
    journal = Publication(root, clock=clock)
    run = journal.start(spec["snapshot"])["run"]
    deadline = time.monotonic() + watch
    while True:
        try:
            result = _poll(journal, run, info, publish, provider)
        except github.Unavailable:
            if time.monotonic() >= deadline:
                raise
            result = dict(status="waiting", reason="GitHub unavailable", run=run)
        remaining = deadline - time.monotonic()
        if result["status"] != "waiting" or remaining <= 0:
            return info | result
        time.sleep(min(15, remaining))
