# Karakana architecture

Karakana turns a project request into an evidence-backed delivery decision. A project supplies its own requirements, permissions and tests. The harness assembles context, checks prerequisites and records outcomes. Start at the repository root. Use symbol search for the names below.

## Find the right owner

| When changing | Start here | Boundary |
| --- | --- | --- |
| Commands and output | karakana/cli.py and subsystem commands modules | Parse and present. Domain modules decide. |
| Project context | memory/ubongo.py, skills, skillpacks, okf and handoffs | Respect project, status and visibility. A suggestion cannot grant authority. |
| Requirements and process | requirements, protocols, milestones and docs/engineering-process.md | A protocol pass checks artifact presence and selected structure. Verify the actual outcome separately. |
| Planning and execution | agents, models, codex, patch, safety and tools | Routing and generated plans cannot authorize effects. Keep provider calls behind explicit execution boundaries. |
| Evidence and improvement | traces, evals, dogfood and improvement | Redact private data. Review proposed changes independently. |
| Delivery | campaigns/delivery and its commands | Separate a prediction, a journaled operation and an observed outcome. |
| Engineering checks | [harness/rules.py](karakana/harness/rules.py) and tests | Give each critical rule a reason, example, corrective action and independent counterexample. |

## Trace a delivery change

1. **Decide.** The CLI loads input. In campaigns/delivery, contract validates the snapshot. selection chooses context and work. [readiness.evaluate](karakana/campaigns/delivery/readiness.py) computes the next step. replay checks repeated and reordered events. These three decision modules use supplied facts only. Use the snapshot's now field. Never read the host clock, acquire a lock, read a file or contact a provider to make these decisions.
2. **Act within authority.** journal.Storage owns the private SQLite transaction boundary. recovery tracks claims, effects and receipts. preview starts disposable applications. pull_request handles publication and independent review. integration checks ordered merges. release qualifies disposable roster builds. These controllers own real time and effect checks. The top-level karakana/release package handles separate project release preparation.
3. **Observe.** preview/runner.py checks HTTP responses and stored records independently. release/stage.py verifies recovery and monitors the running candidate. Check the current grant before each service request and launch. A successful restore alone cannot qualify a failed candidate. Never turn learning advice into operational authority.

## Find a rule before editing

Run `karakana harness explain karakana/campaigns/delivery/readiness.py` for one path or `karakana harness explain --changed --base main` for the changes on your branch. The pilot covers readiness, roster release, runtime diagnosis and [upgrade behavior](docs/delivery/2026-12-17-h3-behavior.md). Run `karakana harness check --changed --base main` to verify the selected rules. Use `karakana harness check` for all eight rules. On failure inspect the location, follow the repair guidance and rerun the check. Use the [engineering record](docs/delivery/2026-12-17-harness-engineering.md) for acceptance, scope and rollback. Keep independent review for design, intent and changes to the checks themselves.


## Verify a version change

Keep the V1 executable and page stable. The opt-in V2 launcher and summary are in
campaigns/delivery/preview/roster_v2.py and teams.py. The separate acceptance
fixture in tests/roster_contract.py owns expected records, team totals and
independent database and HTTP observations. tests/test_harness_upgrade.py
applies one deliberate defect at a time, verifies the exact failure, starts V1
from a closed snapshot and retries V2 using the recovered data. These are
disposable tests. They cannot authorize a live rollout.

## Diagnose a roster failure

Use `karakana harness diagnose` and `karakana harness trace RUN_ID` from the
development checkout. The independent tests/roster_runtime.py observer runs a
fresh disposable service. harness/diagnostics validates the bounded event log
and isolates each run from task traces and release authority. See the
[diagnostic guide](docs/delivery/2026-12-17-h4-runtime-visibility.md#operator-guide)
for reproduction and verification.

## Maintain the engineering guides and checks

Run `karakana harness maintain` before review. The [maintenance guide](docs/delivery/2026-12-17-h5-maintenance.md#operator-guide)
explains how to repair a stale reference or lost check. The read-only scan compares
the rule index with the [reviewed expectations](karakana/harness/maintenance/expectations.py).
The full test suite runs the same scan on every pull request.

## Verify a local capability

The [capability Preview guide](docs/delivery/2026-12-17-h6-capability-preview.md#operator-guide)
covers roster and offline handoff. The registry in campaigns/delivery/preview/catalog.py
defines the product, observer, expected journeys and recovery limits. The controller
runs paired trials and the journal binds their results to the tested inputs. Both
the command and the engineering checks use packaged files. Changes to an observer
or its expected results require independent review.

The [Preview recovery guide](docs/delivery/2026-12-17-h7-preview-recovery.md#operator-guide)
covers interruption and explicit restart. In that package, supervisor.py owns the
foreground process tree and per-run lock. Workers inherit the lock. Progress in
progress.py is committed in the existing delivery journal. A replacement checks
the original settings and trial receipts before finishing verification. An intent
without verified evidence stops replay.

## Recover publication and integration

The [integration recovery guide](docs/delivery/2026-12-17-h8-integration-recovery.md#operator-guide)
covers the publisher, independent reviewer and ordered squash controller.
Delivery continuation.py supervises the foreground CLI. The journal checks
stored publication state and history in the same transaction as each change.
The pull_request adapter verifies the exact open PR and owns reviewer tickets.
The integration adapter admits an ordered merge and verifies the resulting
commit independently. A new controller must reconcile a pending external
effect before starting any successor.

## Coordinate one approved outcome

Start with the [delivery run guide](docs/delivery/2026-12-17-h9-delivery-orchestration.md#operator-guide).
Inside karakana/campaigns/delivery, run.py owns the foreground watch and live
review event. orchestration.py validates scope, checkpoints transitions in
the private journal and derives inputs for the existing controllers.
pull_request/specification.py converts verified roster trials into evidence.
Only the active host assigns a separate reviewer. Only the integration
controller can request a squash. A stage receipt alone cannot finish a group.
