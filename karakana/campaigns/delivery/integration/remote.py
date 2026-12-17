"""Pinned GitHub squash and independent read-back. No direct ref writes."""

from ..contract import _require
from ..pull_request import github


_MERGE = """
mutation($input:MergePullRequestInput!) {
  mergePullRequest(input:$input) { pullRequest { number } }
}
"""
_RECEIPT = """
query($owner:String!, $name:String!, $number:Int!, $base:String!) {
  repository(owner:$owner,name:$name) {
    nameWithOwner
    ref(qualifiedName:$base) { target { oid } }
    pullRequest(number:$number) {
      id state headRefOid headRefName baseRefName
      mergeCommit { oid message tree { oid } parents(first:2) { totalCount nodes { oid } } }
    }
  }
}
"""


def reviewed(pr, plan, candidate, tree):
    _require(pr["number"] == candidate["number"], "Unexpected PR number")
    _require(pr["commits"]["nodes"][0]["commit"]["tree"]["oid"] == tree,
             "Remote candidate tree differs from the local Git object")
    threads = pr["reviewThreads"]
    _require(not threads["pageInfo"]["hasNextPage"] and all(t["isResolved"] for t in threads["nodes"])
             and pr["reviewRequests"]["totalCount"] == 0, "Resolve outstanding review requests and threads")
    verdict = github.review(pr)
    _require(verdict not in ("unknown", "changes-requested")
             and pr["reviewDecision"] in (None, "APPROVED"), "GitHub review is incomplete or blocked")
    if plan["review"] == "human":
        reviewer = candidate["spec"]["destination"]["reviewer"].casefold()
        _require(verdict == "approval-recorded" and any(
            row["author"] and row["author"]["__typename"] == "User"
            and row["author"]["login"].casefold() == reviewer
            and pr["author"] and pr["author"]["login"].casefold() != reviewer
            and row["state"] == "APPROVED" and row["commit"]
            and row["commit"]["oid"] == pr["headRefOid"] for row in pr["reviews"]["nodes"]),
            "Missing current-head human approval from the designated reviewer")
    _require(all(s == "pass" for s in github.checks(pr, plan["checks"]).values()),
             "Required checks changed. Refresh before integration.")


def ready(pr, plan, candidate, tree):
    reviewed(pr, plan, candidate, tree)
    _require(pr["mergeable"] == "MERGEABLE" and pr["mergeStateStatus"] == "CLEAN",
             "GitHub has not confirmed a clean merge")


def squash(intent):
    data = dict(pullRequestId=intent["id"], expectedHeadOid=intent["head"], mergeMethod="SQUASH",
                commitBody="Karakana operation " + intent["operation"])
    github._api("graphql", dict(query=_MERGE, variables=dict(input=data)))


def receipt(plan, intent):
    owner, name = plan["repo"].split("/")
    variables = dict(owner=owner, name=name, number=intent["number"], base="refs/heads/" + plan["base"])
    repo = github._api("graphql", dict(query=_RECEIPT, variables=variables))["data"]["repository"]
    _require(repo["nameWithOwner"] == plan["repo"], "Wrong receipt repository")
    pr = repo["pullRequest"]
    commit = pr["mergeCommit"]
    _require(pr["state"] == "MERGED" and commit and pr["id"] == intent["id"]
             and pr["headRefOid"] == intent["head"] and pr["headRefName"] == intent["branch"]
             and pr["baseRefName"] == plan["base"], "Unconfirmed squash. Inspect the PR before any retry.")
    _require(commit["parents"]["totalCount"] == 1 and commit["parents"]["nodes"][0]["oid"] == intent["base"]
             and commit["tree"]["oid"] == intent["tree"]
             and "Karakana operation " + intent["operation"] in commit["message"].splitlines(),
             "Unexpected parent, tree or operation marker. Reconcile the remote history.")
    _require(repo["ref"]["target"]["oid"] == commit["oid"], "Target moved. Reconcile before continuing.")
    return commit["oid"]
