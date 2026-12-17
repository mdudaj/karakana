# Independent review without routine owner prompts

Karakana helps developers deliver software while the operator retains authority over scope and release. After reviewing PRs 65–69 the owner requested that the harness request independent review and escalate only real issues. The old self-improvement skill required the owner to review every new revision. M4 reported GitHub review status, and its successful review workflow generated a prompt. Neither mechanism dispatched independent technical review.

## Decision, authorization and safety

On 17 December 2026 the owner directed this change after accepting 4d8c45a. Apply that instruction to the review of this change and subsequent in-scope work. Delegate routine technical review to an independent reviewer agent in the active host. The delivery group covers this policy, skill, CLI and tests on a task branch and reviewed PR to mdudaj/karakana main, with squash after review and passing checks. No new permission to contact people, execute live providers, deploy, grant permissions, change branch rules or promote shared knowledge. Preserve existing explicit human-only requirements and accepted scope. A delegated verdict cannot override them.

The delegated default covers routine PR review. Keep the separate human gate on standalone Codex patches, including deletions, renames and patches captured without a project profile. Preserve explicit model execution, patch application, GitHub write and other protected workflow approvals. Do not interpret a patch safety report as a second review request on an already reviewed PR.

Reuse the [M4 adapter](2026-12-17-m4-pull-request.md), [M2 private journal](2026-12-17-m2-recovery.md) and [engineering process](../engineering-process.md). Inspect the two review skills, AGENTS.md, delivery/pull_request, delivery/recovery.py and tests/test_delivery_pr.py. A durable local request and a separate host reviewer preserve the existing trust boundary. Automatically mentioning an arbitrary GitHub user could notify the wrong person. A green prompt job, self-attestation or simply deleting the human gate would leave no independent inspection. The trusted host identifies the real reviewer and implementers. String labels alone cannot authenticate them. Keep the request and verdict separate from GitHub approvals, CI and merge authority.

As a developer I want independent feedback while checks run. As an operator I want only decisions that the team cannot safely resolve. Use existing Typer and JSON output, show the action, exact revisions, reviewer and specific reason. No new UI or database migration.

| Acceptance | Verification |
| --- | --- |
| One local request per confirmed PR and binding, independent of CI timing | Repeated polls and restart keep one request and reuse the verdict. No request on local inspection or for human-only policy. |
| A separate reviewer examines the actual diff and evidence | Reject known workers, stale tickets, wrong revisions, conflicting replies and inactive grants. No review credit for a generated prompt or check. |
| Repair within authority before asking the operator | Return actionable findings for repair. Replace an unavailable reviewer once. Escalate only a concrete decision, authority gap or exhausted reviewer path. |
| Preserve delivery boundaries | PR mode stops at an open PR with passing CI. Independent review guides the integrating host. No merge command, deployment or external messaging. |

Ready for implementation. Add a local review queue in the existing private journal, wire request creation and status to confirmed PR observations, expose claim and result intake, update the example and governing instructions. Exercise failure cases with isolated journals and the real authorized PR with a separate reviewer. Run focused tests, full pytest, deterministic evaluations, skill and memory validation, independent diff review and CI. A verified squash and handoff close the change. Revert the PR to roll back. Retain the journal as audit evidence.

## Host procedure

1. The trusted delivery host records the actual implementer identities. Use the [roster example](../examples/pr-roster.py) with one `--worker ID` per implementer. For custom inputs use `snapshot.review = "automated"` and `destination.workers` with the full list. The existing reviewer field names the role. Keep `--human-review` or the original human policy whenever a human verdict is mandatory. Never downgrade an existing requirement to obtain a pass.
2. Publish with the approved digest in a single pass. Read the `independent` field of the JSON result even if CI is pending (exit 3). A confirmed PR queues one request before CI finishes. A standalone CLI stores and reports the request. The active agent host performs delegation. There is no unattended daemon, live model call or GitHub notification in the CLI.
3. On `delegate`, immediately assign a separate, fresh-context reviewer agent. Pass the assignment, original requirements, evidence, trusted checkout, run ID and its distinct session identity. The reviewer must run `karakana delivery review claim RUN ACTOR` in the same trusted journal. A competing claim loses. Other workers must never submit their own review. Run CI monitoring in parallel. If a monitor refresh is in progress, wait for the fresh observation before claiming or submitting.
4. The reviewer verifies the exact head and base, inspects the actual diff and tests against the acceptance criteria, and checks failure, security and compatibility risks. The reviewer writes a private JSON reply outside the candidate and runs `karakana delivery review submit RUN REPLY.json`. Copy request, head and base from the claim and actor and attempt from its ticket. Include a concrete sanitized evidence summary. For example, the wire format is

```json
{
  "request": "<request digest>",
  "head": "<head SHA>",
  "base": "<base SHA>",
  "actor": "<review session>",
  "attempt": "<ticket attempt>",
  "verdict": "repair",
  "evidence": "The retry path submits twice after a lost response. Add a lookup before the second write."
}
```

5. Refresh `karakana delivery pr SPEC --monitor --json` and inspect both the live PR status and the independent action. The host verifies reviewer provenance from the separate session. The shared local journal trusts that host and cannot authenticate a malicious local writer. An old ticket cannot replace a newer result. A changed candidate, policy or target needs a new binding. Keep a review of the same candidate through ordinary CI waits and restarts. A PR-only completion notice is never permission to integrate.

| Reviewer verdict | Host action |
| --- | --- |
| pass | Record the reviewer's identity and evidence. Continue already authorized integration only after checks and repository requirements pass. Leave suggestions non-blocking. |
| repair | Reproduce and fix the issue, verify the new candidate and repeat review. If a bounded repair cannot resolve it, present the specific remaining blocker and options. |
| decision or authority | Confirm the gap against the existing brief and permissions. If still material, explain impact, recommended resolution and exact decision needed once. |
| unavailable or a 15-minute claim timeout | Assign a different reviewer once. If both attempts fail, report the unavailable review path. Never count a timeout as approval. |

A host without a usable reviewer must try an available authorized alternative or report the concrete capability gap. An unclaimed queue alone never proves dispatch. A host handling a PR outside the adapter must follow the same delegation and escalation policy, recording the reviewer, scope, evidence and verdict in the handoff. Preserve unrelated progress during a hold.

### Repair on an already open PR

Keep the original receipt and review for audit. The M4 adapter deliberately refuses a changed head. The host pushes an authorized fix to the existing task branch, verifies the new head and target directly with GitHub, and delegates a fresh independent review of the full updated diff. Record this direct verdict and its exact scope in the handoff. Never submit it to the previous request or create another PR for the same repair. Recheck the new CI results and repository review requirements before any authorized integration.
