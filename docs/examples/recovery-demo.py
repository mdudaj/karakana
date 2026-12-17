"""Run M2 across fresh CLI processes with synthetic observations in a temporary directory."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


def demo(root):
    def invoke(*args):
        result = subprocess.check_output(
            [sys.executable, "-m", "karakana", "delivery", "recovery", *args],
            cwd=root, text=True,
        )
        return json.loads(result)

    snapshot = json.loads(Path(__file__).with_name("roster-readiness.json").read_text())
    now = int(time.time())
    snapshot.update(now=now, valid_until=now + 600)
    path = root / "example.json"
    path.write_text(json.dumps(snapshot))
    start = invoke("start", path)
    run = start["run"]

    def confirm(key):
        ticket = invoke("claim", run, "fixture-worker")
        assert ticket["key"] == key
        invoke("begin", run, ticket["attempt"])
        return invoke("finish", run, ticket["attempt"], "fixture/" + key)

    def observe(key):
        review = key == "review"
        event = dict(id=key, binding=start["binding"], key=key, status="pass",
                     value=start["proof"][key]["expected"], source="fixture/" + key,
                     until=now + 600, actor="fixture-reviewer" if review else "fixture-checks",
                     role="human" if review else "check")
        path.write_text(json.dumps(event))
        return invoke("observe", run, path)

    print("Synthetic task queue", start["queue"])
    for key in start["queue"]:
        confirm(key)
    for key in start["proof"]:
        if key not in {"review", "pr", "merge", "assembled", "ci.tests"} and not key.startswith("task."):
            observe(key)
    confirm("pr")
    observe("review")
    waiting = invoke("resume", run)
    assert waiting["next"] == "wait" and waiting["proof"]["review"]["status"] == "pass"
    print("After restart, waiting for", waiting["wake_on"])
    assert observe("ci.tests")["queue"] == ["merge"]
    assert observe("ci.tests")["queue"] == ["merge"]
    print("CI received twice, one merge eligible")
    confirm("merge")
    final = observe("assembled")
    assert final["ready_to_finish"] and final["notice"]
    assert invoke("resume", run)["notice"] == final["notice"]
    history = invoke("history", run)
    assert sum(event["action"] == "complete" for event in history) == 1
    print("One local completion record. No external actions.")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory))
