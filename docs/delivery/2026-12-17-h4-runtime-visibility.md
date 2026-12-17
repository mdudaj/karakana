# H4 · Local diagnostics for the roster upgrade

Karakana helps operators complete and verify working capabilities with minimal supervision. When the [roster upgrade](2026-12-17-h3-behavior.md) fails, the developer and independent reviewer need to locate the first failure, reproduce it and verify a repair without inspecting raw requests, customer data or an unrelated run.

## Decision and scope

On 17 December the owner approved H4 runtime visibility after the H3 demonstration. Apply the [approved implementation group process](../engineering-process.md) to feat/h4-runtime-visibility in mdudaj/karakana, targeting main. Publish the branch and PR, require independent review and passing current checks and squash the reviewed head. The workstation owns isolated rehearsal, implementation, tests and review. GitHub runs the existing established and current checks. No deployment, new credentials, external telemetry service, background daemon, permission grant or live data is included.

The [architecture map](../../ARCHITECTURE.md), H3 application and independent tests/roster_contract.py define behavior. The existing traces/store.py accepts general task metadata and updates a shared latest pointer. Use a separate private store for short-lived diagnostic events. Reuse the H3 observer, pinned V1 and real loopback service, the engineering check index and existing checkout fingerprint. Following the [harness engineering assessment](2026-12-17-harness-engineering.md), couple an actionable local command with independent counterexamples. Preserve existing Typer and JSON conventions. Limit output to a concise summary, next steps and an explicit event view. No extra web interface or database migration.

| Requirement | Design and acceptance |
| --- | --- |
| Local diagnosis | Use a fixed runner in a trusted development checkout. Exercise a real upgrade and recovery. Record ordered phases, launches, database checks, role requests, HTTP outcomes, elapsed times and a precise first failed observation. Label expected denials separately from failures. |
| Isolation | Generate a new private ID for each attempt. Read exactly one ID. Bound time, event count, file size and retention. Accept only closed event fields and enumerations, never headers, raw errors, fixture values, paths, ports or response bodies. Test malformed records, parallel runs, missing IDs and secret-like exception text. |
| Reproduction | Rerun the same scenario on unchanged inputs in a fresh process. Compare failure signatures independently of duration. Reject stale inputs. Never replay a saved success as a fresh execution. |
| Repair | Verify the current code against the original unchanged observations. Distinguish disabling a seeded defect from repairing a real broken checkout. An expected injected failure, failed restore or missing evidence cannot count as a healthy run. |
| Review | Exercise a disposable broken checkout, locate the fault from the trace, reproduce, fix and rerun. Test both normal and adversarial behavior. Recheck the installed package, engineering rules, full pytest, deterministic evaluations, skills, memory and hosted checks. |

Implement the CLI, bounded store and summary in karakana/harness and the independent driver beside the H3 tests. Keep the report diagnostic only. The existing base checks and review remain mandatory. To fall back, use the H3 focused pytest command directly. For permanent retirement transition the rule under independent review before removing the feature. Keep all scratch state outside the operator's application data.

## Operator guide

Run in a trusted Karakana development checkout with the development dependencies installed. These commands execute the checkout's application and independent test observer in a fresh Python process. Both local package markers must exist. The observer checks the loaded application and fixture paths against this checkout before starting. The commands use the disposable H3 sample and loopback services only. They do not inspect live traffic or change the release journal.

```bash
karakana harness diagnose --json
karakana harness trace RUN_ID --json
karakana harness diagnose --reproduce RUN_ID
karakana harness diagnose --verify RUN_ID
```

1. Run `diagnose` against the current build. Save its run ID. The summary includes elapsed time, request and launch counts, expected denials, the slowest request, per-phase timings, completed phases and the first failure. The phase timings sum observed operations and exclude orchestration overhead.
2. Inspect that exact ID. The ordered event log groups staging, launch, database, HTTP and shutdown observations by phase. A 403 on an expected write denial or a 409 on a conflicting retry can be correct. A 200 response with the wrong roster can fail. A malformed JSON response preserves the HTTP status and omits the body. Use the named observation and role to narrow the fault before editing.
3. Reproduce on the original checkout. A separate run compares the first failure's phase, operation, role, status code and observation. Different timings are expected. If the checkout changed, use the original revision or proceed to verification after repairing the application.
4. Verify a failed run after the fix. The three independent observer files must match the original. Compare the new status, input fingerprint and completed phases. A changed build requires normal engineering checks and independent review. This command cannot certify a repair or authorize a release.
5. Run `karakana harness check` on the result. To check the diagnostic behavior alone use `karakana harness check tests/roster_runtime.py`.

For a training failure try `karakana harness diagnose --fault viewer-leak`. Other choices are `wrong-groups`, `wrong-receipt` and `changed-row`. Reproduction keeps the injected fault. Verification omits it and labels the new run `control`. An injected failure remains failed even after successful V1 restoration and V2 retry. Verification of a real failure reports `changed-build` or `rechecked`. Inspect the status separately from that label.

A healthy diagnosis exits 0. A failed diagnosis or divergent reproduction exits 1. Invalid input, stale prerequisites and unavailable evidence exit 2. Reading a stored failed trace succeeds when its record is valid. A run can take up to 45 seconds before the observer times out. The timeout terminates its private process group, including a service stuck during startup. Missing or malformed evidence cannot give a passing diagnosis.

## Privacy and retention

The diagnostic channel accepts defined stage, step, role and finding names, HTTP status and numeric timings. It also stores local input digests, an optional parent ID, comparison and fault name. The output omits response bodies, headers, identifiers from the roster, environment values, service addresses and raw exception text. The private directory is `.karakana/diagnostics`. A content-derived 32-character ID selects one record. There is no list, latest pointer, scheduled collector or external exporter. Each record is at most 32 KiB with at most 100 events. Reading expires after 24 hours. Saving another run prunes expired records and retains at most 20. Closing the checkout alone does not trigger deletion.

This is a trusted single-user environment. Local file checks protect against accidental disclosure and substitution. They cannot confine malicious code running under the same account. Use only reviewed checkouts. Keep diagnostic reports separate from delivery receipts and the shared knowledge store.
