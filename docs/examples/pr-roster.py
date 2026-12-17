"""Build a trusted M4 input for the bundled roster only. Run from a Karakana checkout."""

import argparse
import json
from pathlib import Path
import subprocess
import time

from karakana.campaigns.delivery.preview import runner
from karakana.campaigns.delivery.preview.controller import run_preview
from karakana.campaigns.delivery.pull_request.specification import prepare


def git(*args):
    return subprocess.check_output(["git", *args])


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
