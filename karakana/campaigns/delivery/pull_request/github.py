"""Bounded GitHub.com queries. Never print provider output or send credentials to another host."""

import json
import subprocess

from ..contract import _require


_QUERY = """
query($owner:String!, $name:String!, $branch:String!, $head:String!, $base:String!, $file:String!) {
  repository(owner:$owner,name:$name) {
    nameWithOwner
    head:ref(qualifiedName:$head) { target { oid } }
    base:ref(qualifiedName:$base) { target { oid } }
    evidence:object(expression:$file) { ... on Blob { byteSize } }
    pullRequests(headRefName:$branch,first:2) {
      totalCount
      nodes {
        id mergeable mergeStateStatus
        reviewRequests(first:1) { totalCount }
        reviewThreads(first:100) { pageInfo { hasNextPage } nodes { isResolved } }
        number body createdAt state isDraft headRefName baseRefName headRefOid baseRefOid
        headRepository { nameWithOwner }
        author { login __typename }
        reviewDecision
        reviews:latestOpinionatedReviews(first:100) {
          pageInfo { hasNextPage }
          nodes { state author { login __typename } commit { oid } }
        }
        commits(last:1) { nodes { commit {
          oid tree { oid }
          statusCheckRollup { contexts(first:100) {
            pageInfo { hasNextPage }
            nodes {
              __typename
              ... on CheckRun { name status conclusion checkSuite { app { slug } workflowRun { event createdAt } } }
            }
          } }
        } } }
      }
    }
  }
}
"""


class Unavailable(Exception):
    """The provider has not given a usable answer."""


def _api(endpoint, data):
    try:
        response = subprocess.run(
            ["gh", "api", "--hostname", "github.com", "--method", "POST", endpoint, "--input", "-"],
            input=json.dumps(data).encode(), capture_output=True, timeout=25, check=True)
        result = json.loads(response.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        raise Unavailable("GitHub request failed. Check gh access and resume with the same input.") from None
    if not isinstance(result, dict) or result.get("errors"):
        raise Unavailable("Incomplete GitHub response. Resume with the same input.")
    return result


def evidence_url(destination, target):
    return f"https://github.com/{destination['repo']}/blob/{target['head']}/{destination['evidence']}"


def marker(operation):
    return f"<!-- karakana-pr {operation} -->"


def create(destination, target, operation):
    body = (f"Verified candidate `{target['head']}` against `{target['base']}`.\n\n"
            f"[Evidence and reproduction steps]({evidence_url(destination, target)})\n\n"
            f"Review path — {destination['reviewer']}\n\n{marker(operation)}")
    receipt = _api(f"repos/{destination['repo']}/pulls", dict(title=destination["title"], body=body,
                                                             head=destination["branch"], base=destination["base"]))
    if receipt and "number" in receipt:
        return dict(number=receipt["number"], id=receipt.get("node_id"))


def lookup(destination, target, operation):
    owner, name = destination["repo"].split("/")
    branch = destination["branch"]
    variables = dict(owner=owner, name=name, branch=branch, head="refs/heads/" + branch,
                     base="refs/heads/" + destination["base"], file=target["head"] + ":" + destination["evidence"])
    data = _api("graphql", dict(query=_QUERY, variables=variables))
    repo = data["data"]["repository"]
    _require(repo and repo["nameWithOwner"] == destination["repo"], "Repository mismatch")
    for ref in ("head", "base"):
        _require(repo[ref] and repo[ref]["target"]["oid"] == target[ref], f"Missing or changed {ref}. Reverify.")
    _require(repo["evidence"] and repo["evidence"].get("byteSize", 0) > 0, "Missing evidence on candidate")
    pulls = repo["pullRequests"]
    _require(pulls["totalCount"] == len(pulls["nodes"]) <= 1, "Ambiguous PR history. Inspect the branch.")
    if not pulls["nodes"]:
        return None
    pr, = pulls["nodes"]
    _require(pr["state"] == "OPEN" and pr["isDraft"] is False
             and pr["headRepository"]["nameWithOwner"] == destination["repo"]
             and pr["headRefName"] == branch and pr["baseRefName"] == destination["base"]
             and pr["headRefOid"] == target["head"] and pr["baseRefOid"] == target["base"]
             and marker(operation) in pr["body"] and evidence_url(destination, target) in pr["body"],
             "Existing PR does not match this open, reviewable operation. Inspect before retrying.")
    return pr


def checks(pr, names):
    node, = pr["commits"]["nodes"]
    commit = node["commit"]
    _require(commit["oid"] == pr["headRefOid"], "Check results refer to a different head")
    rollup = commit["statusCheckRollup"]
    contexts = []
    if rollup:
        _require(not rollup["contexts"]["pageInfo"]["hasNextPage"], "Too many check results to verify")
        contexts = rollup["contexts"]["nodes"]
    results = {}
    for name in names:
        matches = [item for item in contexts if item["__typename"] == "CheckRun" and item["name"] == name]
        if not matches:
            results[name] = "missing"
            continue
        _require(len(matches) == 1 and matches[0]["checkSuite"]["app"]["slug"] == "github-actions",
                 f"Ambiguous or unexpected provider for {name}")
        check = matches[0]
        workflow = check["checkSuite"]["workflowRun"]
        _require(workflow and workflow["event"] == "pull_request"
                 and workflow["createdAt"] >= pr["createdAt"], f"Stale or unrelated workflow for {name}")
        if check["status"] != "COMPLETED":
            results[name] = "pending"
        else:
            results[name] = "pass" if check["conclusion"] == "SUCCESS" else "fail"
    return results


def review(pr):
    """Report current-head verdicts, never turn a prompt job into an approval."""
    reviews = pr["reviews"]
    if reviews["pageInfo"]["hasNextPage"]:
        return "unknown"
    states = set()
    for row in reviews["nodes"]:
        if (pr["author"] and row["author"] and row["author"]["__typename"] == "User"
                and row["author"]["login"] != pr["author"]["login"] and row["commit"]
                and row["commit"]["oid"] == pr["headRefOid"]):
            states.add(row["state"])
    if "CHANGES_REQUESTED" in states or pr["reviewDecision"] == "CHANGES_REQUESTED":
        return "changes-requested"
    if "APPROVED" in states and pr["reviewDecision"] != "REVIEW_REQUIRED":
        return "approval-recorded"
    return "pending"


def identity(pr):
    """A REST creation acknowledgement may precede the first complete GraphQL observation."""
    number = pr["number"]
    _require(type(number) is int and number > 0, "Invalid PR number")
    result = dict(number=number)
    if pr.get("id") is not None:
        _require(isinstance(pr["id"], str) and 0 < len(pr["id"]) <= 256, "Invalid PR node")
        result["node"] = pr["id"]
    if "author" in pr:
        result["author"] = pr["author"]["login"] if pr["author"] else None
    return result
