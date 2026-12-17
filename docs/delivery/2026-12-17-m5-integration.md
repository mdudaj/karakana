# M5 · Ordered integration

Karakana helps operators receive a working capability across multiple changes without supervising every step. M4 stops at a reviewable PR. A developer needs to resume an approved series, verify the changed target after each squash and demonstrate that the assembled software still works. The operator needs a clear distinction between partial progress and one verified completion.

## Scope and acceptance

The owner requested M5 delivery after the independent review change. Apply the [approved group workflow](../engineering-process.md) to mdudaj/karakana main. Deliver two ordered PRs for this milestone, the integration controller on feat/m5-integration and the separate learning and combined qualification on feat/m5-learning. Recheck the second against the first verified squash. Use the [independent review procedure](2026-12-17-independent-review.md) while CI runs. No deployment, protected branch push, third-party contact or real knowledge promotion. Exercise learning with synthetic private fixtures only.

| Requirement | Decision and evidence |
| --- | --- |
| Explicit integration scope | Dry local inspection by default. A digest of the ordered plan, pinned candidates and explicit squash grant enables writes. Reject PR-only, malformed, stale, revoked or mismatched input. |
| One writer and current evidence | Verify M4 provenance, host review or mandatory GitHub human review, required Actions checks, target, branch, head, clean merge status and review threads before each write. Test negative cases and concurrent recovery. |
| Lost response | Persist intent before squash. Look up the exact merged PR, operation marker, sole parent, resulting tree and target tip. Never blindly repeat an ambiguous write. |
| Assembled outcome | Advance only in order. Require the next head to contain the verified base. Verify the final roster journey against the exact resulting tree. A failed journey leaves the merges recorded and the outcome incomplete. Replay emits no second completion. |
| Learning | Require separately reviewed, scoped roster guidance. Replay, rejection, stale version and rollback tests leave product integration independent. |

## Design and safety review

Reuse the [accepted mode plan](../research/2026-12-17-continuous-delivery-modes.md), [audit](../research/2026-12-17-autonomy-audit.md) and [memory plan](../research/2026-12-17-delivery-memory-plan.md). Inspect delivery/journal.py, recovery.py, pull_request, preview/runner.py, proposals.py and tests/test_delivery_pr.py. GitHub supports [pinning the PR head for merge](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request) and [GraphQL merge inputs](https://docs.github.com/en/graphql/reference/input-objects#mergepullrequestinput). The provider cannot atomically pin the target branch tip with this call. Re-read it before mutation, serialize local writers and check the actual parent afterward. An external race may require operator reconciliation. Never reset or force a remote branch. GitHub protections still apply. Verify observed facts independently of the mutation response.

Use a trusted single-host journal and local Git objects for this Karakana roster pilot. Compare the resulting tree with the reviewed candidate before exercising the installed, matching roster files. Never evaluate arbitrary commands from a plan. The CLI uses short text or JSON with the current step, blockers, integrated SHAs and completion evidence. No new web surface. A separate foreground wait handles pending checks. No implicit service or authentication change.

Ready for implementation. Add the adapter and controller under karakana/campaigns/delivery, exercise fake GitHub failures before using the authorized task PRs, then add scoped promotion and rollback. Execute focused tests, full pytest, skill, skillpack, memory, OKF and deterministic checks. Verify both PRs, target history and assembled result. Record the independent verdicts and transitions in the handoff. Roll back source via reviewed reverts in reverse order. Keep receipts for reconciliation.

## Operator guide

Use the same trusted checkout and private M4 journal for every step. Keep the installed roster server and page identical to the committed candidate. Fetch both commits into the local Git object store. Use [M4](2026-12-17-m4-pull-request.md) to publish the task branch and [delegate its review](2026-12-17-independent-review.md). Keep the exact JSON input used for publication.

Create the following plan only for a named approved integration. This shell example uses the first M4 input and PR number. Adapt the two approved branch names and group ID. The expiry is in Unix seconds. The active host verifies approval and provenance. The digest protects input integrity and conveys no authority by itself.

```bash
python - .karakana/pr.json 123 > .karakana/integration.json <<'PY'
import json, sys, time
spec = json.load(open(sys.argv[1]))
d = spec["destination"]
print(json.dumps(dict(
    mode="integrate", grant="squash", group="roster-v2", repo=d["repo"], base=d["base"],
    start=spec["snapshot"]["target"]["base"], branches=[d["branch"], "feat/second"],
    review="independent", checks=["skill-eval", "pr-review"], valid_until=int(time.time())+3600,
    candidates=[dict(number=int(sys.argv[2]), spec=spec)])))
PY
karakana delivery integrate .karakana/integration.json
karakana delivery integrate .karakana/integration.json --apply EXACT_DIGEST --watch 300 --json
```

Use the digest from local inspection only after comparing the actual plan with the named approval. Keep the original group, target, deadline, branch order and completed candidates. A partial result names the next branch. Build that branch on the reported squash SHA. Verify and publish the next PR, collect fresh review and append its number and exact M4 spec to `candidates`. Inspect and apply the extended plan under the same approved scope. Never reuse earlier review on the new candidate. For a mandatory human path use `review` set to `human` with the M4 human policy and the designated GitHub login as reviewer. A human-only requirement outside GitHub needs separate host verification.

| Result | Action |
| --- | --- |
| local, exit 0 | Inspect only. No network access or journal writes. |
| waiting or reviewing, exit 3 | Resume with the same plan. A watch polls while CI or a claimed review is pending. |
| delegate, repair or escalate, exit 3 | Check the M4 review status. Delegate, repair within scope or resolve the specific blocker. |
| partial, exit 3 | Retain the verified prefix. Supply the next independently verified candidate. |
| held, exit 2 | Inspect the named blocker and `karakana delivery recovery history RUN` for the M4 run. A lost reply triggers read-back on replay. Never repeat a merge with an uncertain outcome. |
| complete, exit 0 | The final tip matches the verified squash, the combined roster journey passed and the journal has one completion receipt. |

Limits include a single GitHub.com repository and local writer journal per group, up to 20 already published candidates, a clean merge and the Karakana Actions jobs. A fresh scope or changed PR needs reconciliation outside the old binding. The host retains responsibility for any additional release or integration gates. A request failure before GitHub receives the mutation can leave an unresolved intent. Verify remote history and reconcile under operator authority. The controller never guesses that a write failed. Removing the plan or changing it prevents further admissions. A mutation already admitted may finish.

Run `python -m pytest -q tests/test_delivery_integration.py` for the fake provider and real local Git and roster journey. Test the installed package on approved PRs only. Compare GitHub's parent, tree, PR and target ref independently with each verified receipt, then replay and inspect the single group notice.

### Repaired heads

If a reviewer finds a blocker before intent, keep the original PR and audit trail. Publish the authorized fix to its task branch and verify the new candidate against the current target. Generate a fresh M4 spec with a new outcome ID. Inspect `delivery pr SPEC --json`. The authorized host links the new evidence URL and operation marker from that output in the existing PR description. Verify the repository, PR number, head and target first. Use `delivery pr SPEC --monitor --json` to confirm the repaired PR twice without a GitHub write. This creates an independent request for the new binding. Replace only the unmerged candidate in the plan and inspect the new digest. No approval, check or receipt from the old head authorizes the repair. Never rebind a pending merge intent.

## Scope of the second PR

The verified first squash d7618c2 advanced the target. The second PR starts at that exact revision. Its independent deliverable is reversible publication in the private roster learning pilot. The trusted host verifies the human decision on a separate proposal and supplies the approved binding and review reference. Require distinct reviewer and author, current asset and guidance fingerprints, fresh scoped receipts and unchanged proposal content. Store versioned changes in the same transactional local journal as proposal decisions. The active view exposes only the reviewed instruction to roster readers. No other project, product PR, repository file, shared skill, deployment grant or acceptance threshold changes. Test replay, stale approval, withdrawal, cross-project inputs, concurrent decisions and rollback. Exercise the two real PRs against their final combined tree separately from synthetic learning tests.

### Private guidance publication

Use `karakana delivery preview --learning`, then [create and inspect a proposal](2026-12-17-m4-pull-request.md#separate-learning-review). Publication is optional. No product step reads this store to obtain authority, review credit or acceptance evidence. The new commands apply only to the roster pilot in the current private journal. Project knowledge for other projects and shared changes still go through their own reviewed Git workflows.

```bash
karakana delivery proposal show PROPOSAL_ID
karakana delivery proposal publish PROPOSAL_ID
karakana delivery proposal publish PROPOSAL_ID --review REVIEW.json --apply BINDING
karakana delivery proposal active --project roster
karakana delivery proposal rollback PROPOSAL_ID
karakana delivery proposal rollback PROPOSAL_ID --apply ROLLBACK_BINDING
```

The first publish command inspects the change without activating it. Provide its binding to the separate human reviewer for the guidance PR. The trusted controller checks the reviewer identity, approved proposal and PR revision, scope and decision against the original review before supplying a local JSON receipt. The local reader checks the fields, issuer role, expiry and exact binding. It cannot authenticate an arbitrary writer to the controller's private files. Do not infer a decision from a product review or a green workflow.

| Receipt field | Required value |
| --- | --- |
| project, role, verdict | `roster`, `human`, `approved` |
| reviewer | Independent reviewer's identifier |
| reference | Separate review URL of the form `https://github.com/mdudaj/karakana/pull/NUMBER` |
| binding | Exact digest from inspection, covering the proposed content, source evidence, action and parent version |
| until | Expiry in Unix seconds |

Creation, rejection, publication and rollback serialize in the original private journal. Re-read the binding after another decision. A changed base, candidate or guidance requires regeneration and review. Repeating an accepted receipt returns the historical revision and current active identity without writing. An old receipt cannot reactivate a rolled-back change. The active view revalidates the local evidence on every read and returns only the scoped instruction and version metadata. The rollback command inspects the previous version first and requires its own current binding. It restores the previous valid instruction or the original empty state. If the prior evidence is revoked or unreadable, inspection returns an empty target and a distinct binding with `fallback` set to `empty-guidance`. The previous restoration binding is invalid. It never rewinds history. Revoked or missing evidence holds affected reads. Delivery remains independent.

Run `python -m pytest -q tests/test_delivery_learning.py` to exercise the private lifecycle using temporary data and synthetic decisions. No test contacts a human reviewer or writes to GitHub.
