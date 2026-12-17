# H8 · Continue interrupted publication, review and integration

A developer working through an approved delivery needs the host to survive an interrupted controller without opening another PR, losing a valid independent review or repeating a squash. On 0cf2126 the controllers already journal intent and verify remote receipts. A replacement can wait on a live publication lease, a lost claim response cannot be recovered by claiming again, and a stored integration completion can bypass later withdrawal. The CLI has no controller replacement loop for these stages.

## Authority and design

The owner approved H8 on 17 December. Follow the [approved group process](../engineering-process.md) on feat/h8-integration-recovery in mdudaj/karakana targeting main. Deliver one PR, delegate fresh independent technical review and squash the reviewed revision after passing checks. Use disposable local Git repositories, synthetic provider replies and workstation verification. Only the delivery PR uses GitHub and the existing hosted checks. No deployment, new credentials, daemon, live fault injection, grant extension or widening of publication or merge authority.

## Acceptance and verification

| Need | Decision and proof |
| --- | --- |
| Continue safely | Bound foreground controller replacements and retain the original input digest, watch deadline and authority. Keep local inspection free of effects. Exercise real process death and restart using the same inputs. |
| Publish once | Serialize publishers and confirm the exact remote operation, refs, evidence and PR. Reclaim only before intent. Hold absent or conflicting evidence after intent. Test stale authority, provider failure, contention and corrupted receipts. |
| Preserve independent review | Recover the original live ticket for the same actor and replay the same verdict. Keep worker exclusions, candidate binding, expiration, fallback and human gates. Expose delegation during CI waits to the active host. |
| Squash once | Keep ordered prefix, scope, pinned head, current checks and independent verification. Reconcile an interrupted squash by exact receipt only. Check authority for successors and completion, preserve a single notice and hold damaged history. |
| Keep the rule visible | Document operator recovery and add protected cases to the engineering inventory. Run prior and current cases, focused and full tests, evaluations, installed package checks, independent review and post-merge verification. |

Ready for implementation under the trusted local journal and trusted host model. Revert through a reviewed PR if needed. Retain private journals and verify any outstanding remote effects before changing controller versions.

## Operator guide

Use the same trusted workstation, private journal, Git checkout and installed Karakana build throughout the operation. Follow the existing M4 PR, independent review and M5 ordered integration procedures. Local inspection stays local. The following commands illustrate separate stages with placeholders for previously approved inputs and digests.

```bash
karakana delivery pr SPEC --publish SPEC_DIGEST --watch 300 --json
karakana delivery pr SPEC --monitor --watch 300 --json
karakana delivery review claim RUN_ID ACTOR
karakana delivery review submit RUN_ID REPLY
karakana delivery integrate PLAN --apply PLAN_DIGEST --watch 300 --json
karakana delivery recovery history RUN_ID
```

The foreground CLI can replace a crashed publication, watched monitor, reviewer command or integration controller twice per invocation. It preserves the input digest and remaining watch interval. An ordinary failure, interrupt or termination ends that invocation. After launcher loss, repeat the original authorized command with the unchanged input in the same directory. To check a PR without publication authority, use monitor. A one-shot monitor or a direct library call runs within its own process. Never discard the journal or create a different outcome to bypass a pending intent.

| Surviving evidence | Next action |
| --- | --- |
| Claimed without intent | The exclusive publisher can retire the unused claim. Only the original approved publish command can create a PR. |
| PR intent | Look up the original operation on the exact repository, branch, head and base with its evidence link. A matching open PR can settle immediately. A missing or conflicting result holds the write. A new outcome on the same branch cannot bypass uncertainty. |
| Delegate or reviewing | The host assigns the independent reviewer as soon as the request is visible, even during CI. Only that session repeats its claim to retrieve the same live ticket. Submit the same pinned reply after a lost acknowledgement. Reassignment after expiry or explicit unavailability uses the existing one-fallback policy. |
| Review result | The host preserves a pass for unchanged inputs. Repair or escalation follows the recorded verdict. Integration refreshes CI, GitHub review and branch gates. A human-only path still requires the designated human. PR completion alone grants no merge authority. |
| Squash intent | Read the remote PR, marker, exact parent, tree, head and target. A pending intent never dispatches a second mutation. A verified prefix can continue within its original grants. On withdrawal, reconciliation may record a receipt while further work and completion stay held. |
| Unknown or damaged | Inspect local history and the provider before further action. An intent may survive even when no request reached GitHub. Absence alone cannot prove that a write is safe. Escalate unresolved effects or authority gaps to the operator. |

A digest binds content. The host establishes authority and reviewer identity. Each new publication stores a consistency checksum over its state, attempts, observation IDs and history, including integration records. Mismatches block further writes. This assumes a trusted user, checkout, provider, clock and single-host SQLite journal. It cannot detect coordinated rewriting, deletion of the entire workspace or a restored older database. Keep the original build available to inspect pre-H8 unsealed runs and reconcile outstanding work before upgrading. New controllers refuse to resume an unsealed publication or its integration group. Do not mix old and new writers.

The protected tests use a disposable Git repository, the packaged roster application and a local stand-in for GitHub. They terminate controllers at committed boundaries and count actual requests to the stand-in. Run `karakana harness explain karakana/campaigns/delivery/continuation.py` to locate the rule. No test requires a live GitHub account.

Independent review found two gaps in the first revision. A predecessor that lost input, CI or review readiness could still admit its successor. The controller now evaluates all publication holds for every verified predecessor before advancing or returning completion. A pre-H8 unresolved publisher intent has no trusted branch identity. It blocks new publication until reconciled on the original build, even under a new outcome ID. Regression tests cover both active and expired leases.

The same review reproduced a missing remote PR after an earlier confirmed receipt. An empty lookup cannot authorize a second create on that branch under a new outcome. For an older receipt without branch identity, a matching destination policy or candidate head also holds creation. Verify the existing PR and link the fresh operation before using monitor for an approved repair. A separate reviewer must check the repaired candidate.

A second reviewer terminated the launcher during a provider lookup. An orphan could previously admit a new create after termination. The supervised controller now checks its original parent at entry, at reviewer transaction boundaries and before dispatching a create or squash. An external request already sent may still finish. Preserve the journal and reconcile that intent after restart. Tests terminate the actual launcher during a paused provider read and wait for the child to release its writer lock before checking the effects.

Independent review reproduced a changed PR number between the two repair reads and on restart. The first positive lookup now pins the branch, PR number, available provider node and author before the observer claim. The creation acknowledgement also contributes its PR number and available node. Active or expired attempts, new outcomes on the branch and the final integration read must agree. An empty lookup after that observation cannot authorize creation. A repaired head still requires fresh checks and review on the same PR.
