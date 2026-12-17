# Delivery readiness

For durable local ownership, restart and evidence intake, see [M2 delivery recovery](delivery/2026-12-17-m2-recovery.md).

Use this read-only pilot to inspect a planned outcome before assigning work. It answers three questions. Can a step start now? Can the remaining path proceed without a known human checkpoint? Does the snapshot contain every required observation?

**Trust boundary.** The result is conditional on the supplied snapshot. It cannot authenticate an observer, check a real branch or environment, establish permission or prove that an application ran. It makes no model calls, starts no workers, acquires no locks and sends no notifications. The existing campaign simulator is unchanged. Treat fixtures as synthetic. Never use this report as a live authorization gate.

## Try the roster example

Run from the repository root with Karakana installed.

```bash
snapshot=docs/examples/roster-readiness.json
karakana delivery readiness "$snapshot"
karakana delivery explain "$snapshot" --json
karakana delivery replay "$snapshot" --json
```

The [example](examples/roster-readiness.json) predicts that tasks A and B can start together. The operator chose Integrate. The outstanding human review prevents unattended completion. An invalid roster must save zero rows. Correction, retry and restart must each leave exactly eleven.

Set `strategy` to `sequential` in a copy to select only A. With the default strategy, give both tasks the same database resource to see B wait on a conflict. Remove the merge grant and notice that authorized preparation can still proceed.

`readiness` and `explain` expose the same full decision in text or JSON. Look at `next`, `wake_on`, `holds`, `checkpoints`, `deferred` and the individual proof rows. The owner resolves unresolved inputs. The `effects` list is always empty. A valid report exits 0 even when work is held. Invalid input or a replay mismatch exits 2. Consumers must inspect the readiness fields.

`replay` folds events by sequence again after reversing their transport order and repeating one receipt. Use `--expect reviewed-report.json` for a full comparison against an independently checked JSON decision. The comparison includes the supplied clock. Model a restart by resupplying the snapshot and receipts. Durable state and live wake-ups belong to M2.

## Build a version 1 snapshot

Start with the example. Use one outcome per JSON file and only sanitized inputs. No URLs or paths are dereferenced. Unknown fields, duplicate JSON keys and files over 2 MB are rejected. Identifiers use letters, digits, dots, hyphens and underscores with an alphanumeric first character. Give each project and delivery group a unique outcome identity.

| Input | Meaning |
| --- | --- |
| `target` | Project, versioned outcome, scope, mode, candidate head, base, environment and policy revision. Increment the outcome version when acceptance or authority boundaries change. A release may also name an immutable `build`. |
| `owner`, `now`, `valid_until`, `state` | Decision owner, nonnegative integer clock and exclusive grant expiry on the same time scale. Only `active` can advance. Other states are `paused`, `cancelled` and `revoked`. |
| `strategy` | Optional. Adaptive is the default. Use lowercase `adaptive`, `sequential` or `parallel`. All respect capacity, risk and locks. Adaptive recomputes feasible concurrency from each new snapshot. |
| `grants` | Current scoped actions. Use `explore` for research, `preview` for local verification, then `publish`, `merge` and `release` as required. A mode never supplies its own grant. |
| `ready` | Affirmed prerequisites. `inputs` covers approved scope, baseline, tools and fixtures. `cloud`, `monitor` and `recovery` cover unattended hosting, wake-ups and recovery. `ci` and `review` cover check access and review configuration. `rollout` covers environment, window, thresholds and approved recovery plan. |
| `review`, `checks` | Review policy (`human` or `automated`) and required CI check names. Use automated only where permitted. A missing human verdict for integration appears as a checkpoint. |
| `capacity` | Total slots, group concurrency ceiling `risk_limit`, remaining group and shared budgets after existing reservations, and external `busy` claims with repo and resources. Include the shared resource `integration` for a merge already in progress. One positive cost unit per task at minimum. Optional top-level `repairs_left` defaults to zero. Supply updated balances after each event. |
| `tasks` | One to 50 tasks. Include a unique ID, canonical repository lock identity shared by linked worktrees, exclusive lowercase resource names, dependencies, cost, location (`cloud` or `local`) and confirmed isolation. Optional `blocked` names a missing prerequisite. Use `active: true` for a running task. |
| `journeys` | Nonempty map from required journey IDs to expected booleans, integers or short strings. For Explore these describe the evidence and proof plan. |
| `context` | Approved section metadata, required IDs, topic keywords and character limit. Selection considers permitted active sections for the exact project. Required sections come first and any missing or oversized requirement holds work. Optional exact tag matches fill remaining capacity. Use the selected IDs and revisions for inspection. No production prompt is rewritten. |

### Supply observations

Run readiness with an empty `events` array to see the binding and expected keys. The digest pins the target, mandatory section revisions, task dependencies and resources, review policy, checks and expected journey values. Record the binding **when the observation is made**. Never relabel an old observation with a new binding. Recheck current grants separately.

Each event needs an integer `seq`, the original `binding`, a proof `key`, `kind`, `status`, typed `value`, exclusive integer expiry `until` and short evidence reference `source`. Example shape with an illustrative binding that deliberately cannot pass a real check follows.

```json
{"seq": 1, "binding": "example-only", "key": "journey.invalid", "kind": "observed", "status": "pass", "value": 0, "until": 90, "source": "test/invalid-file"}
```

Only `observed` events from the applicable snapshot count. `claim` and `simulation` never satisfy a requirement. Use `pass`, `fail`, `pending` or `uncertain`. A lost acknowledgement requires reconciliation. Never infer failure from a timeout. The latest applicable observation wins. Exact repeats are harmless. Conflicting records at the same sequence are invalid. Refresh downstream receipts that predate reconciled prerequisites.

| Destination | Mandatory evidence in addition to every `task.ID` and `journey.ID` |
| --- | --- |
| `explore` | Sources, decision, alternatives and limits. No implementation. |
| `preview` | Clean start, launch, recovery and persistence. Capability adds handoff and denied access. System adds installation, restore and load. |
| `pull-request` | Preview, PR and all `ci.NAME` checks. Review is informational. Stop before merge. |
| `integrate` | PR evidence, current review, merge receipt and verified assembled journey. Model successive candidates with a fresh base and binding after each merge. |
| `release` | Integration, deployment, health and recovery drill. A named immutable build replaces publication and merge stages with an `integrated-build` observation matching that ID. Failed health stops rollout. |

## Verification and limits

Run `python -m pytest -q tests/test_delivery.py tests/test_eval_runner.py tests/test_improvement_analyzer.py`. The [qualification plan](research/2026-12-17-autonomy-audit.md) covers 60 baseline scenarios, seven scheduling cases and additional controls. Tests exercise the scheduler, evidence grading, replay, isolation and CLI. The approved [delivery design](research/2026-12-17-continuous-delivery-modes.md) and [memory plan](research/2026-12-17-delivery-memory-plan.md) describe subsequent work.

Default skill evaluations continue to grade instructions. Explicit live evaluations grade the response separately, reject empty answers and full prompt echoes, and warn without a provider call where no positive response criterion exists. Text matches never prove external work. Project-specific improvement analysis now excludes foreign and unscoped traces before applying the result limit.
