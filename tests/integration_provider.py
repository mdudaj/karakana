"""Disposable gh replacement. No network, credentials or subprocess access."""

import json
from pathlib import Path
import sys


def main():
    data = json.load(sys.stdin)
    path = Path("provider")
    pr = json.loads(path.read_text())
    repo = dict(nameWithOwner="example/karakana")
    variables = data.get("variables", {})
    if "body" in data or "input" in variables:
        with Path("writes").open("a") as log:
            if "body" in data:
                print("create", file=log)
                pr["body"] = data["body"]
            else:
                print("squash", file=log)
                mutation = variables["input"]
                assert mutation["expectedHeadOid"] == pr["headRefOid"] and mutation["mergeMethod"] == "SQUASH"
                pr.update(state="MERGED", mergeCommit=dict(
                    oid="d" * 40, message=mutation["commitBody"], tree=pr["commits"]["nodes"][0]["commit"]["tree"],
                    parents=dict(totalCount=1, nodes=[dict(oid=pr["baseRefOid"])])))
        path.write_text(json.dumps(pr))
    elif "number" in variables:
        repo.update(ref=dict(target=dict(oid=pr["mergeCommit"]["oid"])), pullRequest=pr)
    else:
        nodes = [pr] if pr["body"] else []
        repo.update(head=dict(target=dict(oid=pr["headRefOid"])), base=dict(target=dict(oid=pr["baseRefOid"])),
                    evidence=dict(byteSize=25), pullRequests=dict(totalCount=len(nodes), nodes=nodes))
    print(json.dumps(dict(data=dict(repository=repo))))


if __name__ == "__main__":
    main()
