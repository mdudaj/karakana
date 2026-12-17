# H9 · Run an approved delivery

Karakana helps developers deliver verified capabilities without supervising every transition. On ec5e877 each stage can recover, but a host must still assemble inputs, switch controllers and track the final result. A developer should be able to inspect one bounded outcome, authorize its digest and resume the same work after an interruption.

The owner approved H9 on 17 December. Follow the [engineering process](../engineering-process.md) on feat/h9-delivery-orchestrator in mdudaj/karakana targeting main. One PR, independent delegated review, then squash the reviewed revision after passing checks. Run checks and drills on the workstation with disposable repositories and simulated providers. Only this PR and its hosted checks use GitHub. No deployment, new credentials or background service.

## Acceptance and design

| Need | Decision and proof |
| --- | --- |
| Predictable stops | Reuse the five existing mode boundaries. Inspect locally before applying an exact plan. Reject mismatched authority, changed inputs and expired grants. |
| Autonomous progress | Run adaptive or explicitly scheduled capability previews, derive roster publication and integration inputs, and watch CI and review within one invocation. Exercise a separate host consuming a live assignment. |
| Safe continuation | Reuse supervised controllers, stable identities and existing receipts. Test interruption, duplicate invocation, changed evidence and one stable completion notice. |
| Independent gates | Keep implementer exclusions and mandatory human review. Exercise failure and retry boundaries with a disposable provider. |
| Legible enforcement | Document usage and limitations, protect focused tests and run established and current checks, full regression, evaluations, installed-package verification, independent review and post-merge verification. |

## Operator guide

Use a trusted workstation with a matching Karakana package, Python and Git.
Run from the same directory throughout. Here is a local example for a new
disposable directory with Karakana installed.

```sh
python - <<'PY' > outcome.json
import json, time
print(json.dumps(dict(version=1, outcome="paired-demo", mode="preview",
    capabilities=["roster", "offline-handoff"], grants=["preview"],
    valid_until=int(time.time()) + 900)))
PY
karakana delivery run outcome.json --json
karakana delivery run outcome.json --apply APPROVED_DIGEST --json
```

Inspect the plan and local fingerprints. Substitute the returned `approval`
when this exact scope is authorized. A digest identifies inputs. Authority
comes from the operator or an existing delegation. Reuse approval for the
same work. A changed plan, target or verifier needs fresh inspection.

| Mode | Input and stopping condition |
| --- | --- |
| explore | Wrap an M1 research snapshot in `{"mode":"explore","snapshot":…}`. Supply only the explore grant. Evaluate observed sources, alternatives, decision, limits, tasks and journeys at the current clock. The host supplies the research. |
| preview | Use the example above with one or both capabilities. Require matching full and targeted journeys and committed recovery evidence for each. |
| pull-request | Use the roster plan below with only preview and publish grants. Finish on the matching open PR, both checks, resolved threads and a current review. |
| integrate | Add the merge grant. Require all PR gates, a clean pinned squash, verified parent, tree, operation and target, and a passing combined journey. |
| release | Supply the [M6 plan](2026-12-17-m6-release.md) directly. Require its completed ordered integration and two verified revisions, explicit qualify-and-restore grant and observation window. Success means qualified on disposable loopback. No deployment occurs. |

Preview uses at most two worker slots. With both capabilities, adaptive
(default) and parallel schedule one worker per capability, serializing its two
trials. With one capability they can run both trials together. Set
`"strategy":"sequential"` for one trial at a time across the group.
The local grant must cover the original five-minute Preview window.
Publication captures the verified evidence at handoff and lasts at most
one hour, capped by the plan expiry. Withdrawal or damaged evidence stops
continuation. No restart extends a grant.
The controller rechecks the plan, launcher and deadline after Git and journal
reads before each remote write. A withdrawn release records a terminal stop.
Replaying a qualified receipt within the grant needs no new observation window.
The publisher and squash controller share the same branch lock through the
last remote check and squash dispatch. Notice creation and replay verify the
current stage grants in the same transaction as the completion record.
Keep the default SQLite rollback journal mode. Its read lock prevents a
control update from committing during the final plan and deadline checks.
A write already admitted may finish after subsequent withdrawal. Only current
passing observations determine the deadline for a squash.
The publication poll ID must still match at the final review check and at
PR completion. A newer monitor invalidates a stale response even when CI
stays green. The engineering suite has a four-minute process limit to allow
for concurrent subprocess drills. Missing or incomplete results still fail.

### Publish a prepared roster branch

The host prepares, commits and pushes an approved branch before this
workflow. Supply full local Git object IDs, a nonempty tracked acceptance
record and matching packaged roster files. The existing GitHub adapter
uses authenticated gh access. Replace every example value with the approved
target and use an absolute Unix expiry in seconds.

```json
{
  "version": 1, "outcome": "roster-import-17", "mode": "pull-request",
  "capabilities": ["roster"], "grants": ["preview", "publish"],
  "valid_until": 0, "head": "HEAD_SHA", "base": "BASE_SHA",
  "checks": ["skill-eval", "pr-review"], "review": "independent",
  "destination": {
    "repo": "OWNER/REPO", "branch": "feat/roster", "base": "main",
    "title": "Verify roster import", "evidence": "docs/acceptance.md",
    "reviewer": "technical", "workers": ["implementer-session"]
  }
}
```

List every implementer. For a mandatory human gate omit workers, set review
to human and name the designated GitHub login in reviewer. The host still
honors provider policy. The remote workflow supports one pinned roster PR
per outcome. Use the existing ordered integration command for multiple
dependent branches. A single new squash cannot satisfy M6 on its own.

### Host procedure and recovery

1. Keep the command running and consume stderr line by line. Each JSON
   `delegate` event contains the publication run and an independent request
   with exact assignment, revisions, exclusions and attempts. Plain recovery
   diagnostics can also appear. Deduplicate by request and attempt count.
2. Assign a separate reviewer in fresh context. Use
   `karakana delivery review claim RUN ACTOR` and
   `karakana delivery review submit RUN REPLY.json` in this directory.
   Follow the repository review procedure. Recover a lost ticket with the same
   actor. If a refresh is in flight, retry once the PR is confirmed. Use a
   distinct reviewer for the single fallback. Never fabricate a verdict.
   A bare terminal cannot supply a reviewer or launch a model.
3. The default watch polls for up to 300 seconds. Use `--watch 0` for one
   pass or up to 3600 seconds for a longer interval. In-flight work can finish
   beyond the polling window. Consume the final JSON on stdout. Exit 0 means
   local inspection, complete or qualified. Exit 3 includes pending work,
   repair, escalation or a stopped exercise. Resume pending work automatically
   with the same command. Exit 2 means invalid inputs or a held gate.
   Investigate the reason before retrying. Handle repairs on a newly
   verified candidate and request fresh review.
4. Keep the private journal and the original plan. Use the top-level notice
   as the completion deduplication key. Its value repeats on verified replay.
   Inspect `karakana delivery recovery history RUN` for individual operations.
   Reconcile uncertain writes with the existing provider receipts before
   proceeding. To stop, end the foreground watch and withdraw the relevant
   journal grant. Already admitted isolated trials may finish. Reverting
   the CLI change cannot undo a PR or a squash.

To verify modifications, inspect orchestration.py and the matching stage
controller, then run `python -m pytest -q tests/test_delivery_run.py`,
`karakana harness check` and the complete suite. The simulated provider
records real subprocess requests without contacting GitHub. For rollback,
preserve the journal, revert this change and use the previous stage commands
only after reconciling existing intent on the original build.
