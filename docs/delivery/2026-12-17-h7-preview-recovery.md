# H7 · Resume an interrupted local Preview

A developer needs a verified capability even when its controller dies. On the H6 build at 316c2ce, stopping after a claim, a finished trial and the first observation preserved the journal decision but lost the controller's in-memory results. The developer had to start over.

## Decision and authority

The owner approved persistent execution and recovery on 17 December. Apply the [approved group process](../engineering-process.md) to feat/h7-preview-recovery in mdudaj/karakana targeting main. Publish one PR, obtain independent delegated review, pass checks and squash the reviewed revision. Use workstation development and disposable local trials with the existing GitHub checks. Preserve the [H6 capabilities](2026-12-17-h6-capability-preview.md), existing mode boundaries, independent review and human escalation for genuine uncertainty. No daemon, deployment, live data, arbitrary commands, grant renewal or learning promotion.

## Acceptance and verification

| Developer need | Implementation and proof |
| --- | --- |
| Continue after controller loss | Supervise the same run locally with bounded replacements. Test actual process loss, isolated workers and an explicit restart by run ID after launcher loss. Keep JSON output usable. |
| Preserve verified work | Persist typed trial evidence, bind it to the attempt and inputs and resume partial verification. Test both reviewed capabilities, parallel and sequential execution, a single completion and stable learning draft. |
| Prevent duplicate effects | Fence overlapping controllers. Reclaim only unstarted work. Reconcile durably verified results and hold unproven dispatched work. Test missing evidence, revocation, changed inputs and cancellation. |
| Maintain the contract | Extend the engineering rule, inventory and [architecture map](../../ARCHITECTURE.md). Verify installed commands and counterexamples, existing and candidate checks, full pytest, evaluations, independent review and post-merge tree. |

The bounded local design is ready for implementation. Roll back via a reviewed revert including the protected rule change. Retain historical journals and start fresh on a changed build.

## Operator guide

Run in the same trusted local workspace on Linux, with a private journal and a filesystem supporting flock. Start a Preview normally. The launcher prints the run ID on stderr before starting the controller. Standard output stays available for JSON.

```bash
karakana delivery preview --capability offline-handoff --json
karakana delivery recovery resume RUN_ID
karakana delivery preview --resume RUN_ID --json
```

Replace RUN_ID with the printed ID. The second command inspects the journal. The third continues that exact run if the launcher was lost. It takes only the optional JSON flag. It restores the capability, strategy and learning choice. A completed run returns its original notice and checked trials. Preserve the private .karakana/delivery directory including its lock files. The supervisor runs in the foreground and never scans other projects or starts on boot. Interactive sessions and direct library calls have their own process lifecycle.

The CLI replaces an abruptly lost controller up to twice per invocation. It stops on an ordinary application error, explicit interrupt or termination. Each worker inherits the exclusive run lock so a replacement waits for surviving workers. A worker that exits abruptly triggers the same bounded recovery. Each claim has a 120 second lease. The original five minute authorization never extends. The controller rechecks current inputs, permissions, gates and typed results. It can reclaim a claim without intent, settle a verified checkpoint including after lease expiry, or finish recording the independent observations. The checkpoint is written after the trial shuts down. Retrying verification uses stable observation IDs and one completion notice.

A dispatched trial without a verified checkpoint remains uncertain and retains its reservation. Inspect the history and surviving processes before deciding on a fresh isolated run. Never clear locks, manufacture a receipt or repeat a write to guess its outcome. A grant withdrawal, changed build, damaged evidence or expired run stops continuation. Earlier Preview versions require a fresh run. A missing or conflicting local learning draft cannot prove completion. This design assumes trusted local code, user and journal storage. It provides no cross-host locking or recovery for external effects.

Run `karakana harness explain karakana/campaigns/delivery/preview/supervisor.py` to locate the enforced tests. The recovery suite kills disposable processes after committed transitions and checks intent, verified evidence and completion counts. It also races two replacements, loses a launcher and tampers with saved evidence. The existing CLI failure test for the offline observer remains in place. The roster observer injection uses the same controller in process so the test can replace its database probe.

Independent review of the first candidate exposed missing or contradictory intent rows, a missing completion notice and a missing observation ID. Recovery now checks the attempt transitions against history before reclaiming work. It also compares the saved notice with the completion record and matches observation IDs and fingerprints against both verified events and history. Any disagreement holds the run. The regression suite removes or changes each record in a disposable journal.

Fresh review also found that removing a failed task event could reopen the task and that a generic journal reader could still see completion after losing monitoring or recovery readiness. The journal now checks the entire ordered task event list, including failures. It withholds completion while either required checkpoint is missing and reuses the original notice if readiness returns within the grant.

A further independent probe restored a revoked state and inflated a zero repair budget by changing one saved field in each disposable journal. The controller reconstructs the original plan from the registry, checks its admission digest, applies recorded controls in generation order and accounts for committed intents. The stored plan must match this reconstruction. This protects against incomplete or inconsistent records under the trusted local storage assumption. An actor able to rewrite all records coherently is outside this model.
