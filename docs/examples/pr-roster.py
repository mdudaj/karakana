"""Build a trusted M4 input for the bundled roster only. Run from a Karakana checkout."""

import argparse
import json
from pathlib import Path
import subprocess
import time

from karakana.campaigns.delivery.preview import runner
from karakana.campaigns.delivery.preview.controller import JOURNEYS, run_preview
from karakana.campaigns.delivery.pull_request.controller import inspect
from karakana.campaigns.delivery.readiness import evaluate
from karakana.campaigns.manifest import digest


def git(*args):
    return subprocess.check_output(["git", *args])


def prepare(destination, head, base, trial, now):
    """Only the roster verifier supplies observations. The publication grant still needs CLI opt-in."""
    project = "karakana"
    evidence = "preview/" + trial["run"]
    plan = {
        "version": 1, "owner": "roster-controller", "strategy": trial["strategy"],
        "target": dict(project=project, outcome="roster-" + trial["run"], head=head, base=base,
                       environment="disposable", policy=digest(destination), scope="capability", mode="pull-request"),
        "now": now, "valid_until": now + 3600, "state": "active",
        "grants": ["preview", "publish"], "ready": ["inputs", "monitor", "recovery", "ci", "review"],
        "review": "automated" if "workers" in destination else "human", "checks": ["skill-eval", "pr-review"],
        "tasks": [dict(id="roster", repo=project, resources=[], depends_on=[], cost=1,
                       isolated=True, location="local")],
        "capacity": dict(slots=1, risk_limit=1, budget=2, shared_budget=2, busy=[]),
        "context": dict(required=["policy"], keywords=[], limit=100, sections=[
            dict(id="policy", project=project, revision=trial["candidate"], active=True, allowed=True,
                 tags=[], chars=64)]),
        "journeys": JOURNEYS, "events": [],
    }
    seal = evaluate(plan)["binding"]
    if not trial["ready_to_finish"] or not trial["notice"] or trial["trials"]["full"] != trial["trials"]["targeted"]:
        raise ValueError("Incomplete or divergent Preview")
    results = {"task.roster": True} | trial["trials"]["targeted"]
    for seq, (key, value) in enumerate(results.items(), 1):
        plan["events"].append(dict(seq=seq, key="journey." + key if key in JOURNEYS else key,
                                   kind="observed", status="pass", binding=seal, value=value,
                                   until=plan["valid_until"], source=evidence))
    spec = dict(destination=destination, snapshot=plan)
    inspect(spec, now)
    return spec


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("title")
    parser.add_argument("--reviewer", default="independent-reviewer")
    parser.add_argument("--worker", action="append", help="Implementer session ID. Repeat for all workers.")
    parser.add_argument("--human-review", action="store_true", help="Preserve a mandatory human review path.")
    parser.add_argument("--base", default="main")
    parser.add_argument("--evidence", default="docs/delivery/2026-12-17-m4-pull-request.md")
    args = parser.parse_args()
    head = git("rev-parse", "HEAD").decode().strip()
    base = git("rev-parse", "--verify", "--end-of-options", "refs/remotes/origin/" + args.base).decode().strip()
    branch = git("symbolic-ref", "--short", "HEAD").decode().strip()
    destination = dict(repo=args.repo, title=args.title, branch=branch, base=args.base,
                       reviewer=args.reviewer, evidence=args.evidence)
    if not args.human_review:
        if not args.worker:
            parser.error("Name each implementing --worker, or use --human-review for a mandatory human gate")
        destination["workers"] = args.worker
    for path in Path(runner.__file__).parent.iterdir():
        if path.suffix in (".py", ".html"):
            if path.read_bytes() != git("show", f"{head}:karakana/campaigns/delivery/preview/{path.name}"):
                raise SystemExit("Install the Preview from the candidate before preparing the spec.")
    trial = run_preview(Path.cwd())
    print(json.dumps(prepare(destination, head, base, trial, int(time.time())), indent=2))
