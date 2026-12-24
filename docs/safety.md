# Karakana Safety

Karakana is designed around reviewable local artifacts and explicit opt-in gates.

## Defaults

- Dry-run behavior by default.
- No live model calls unless `--live` is passed on supported commands.
- No GitHub writes unless explicit write flags are passed.
- No Codex execution unless `--execute` is passed.
- No patch apply or commit unless `--write` is passed.
- No push, PR creation, merge, deployment, or package publishing by default.

## Secret Handling

Karakana redacts common secret-like values in traces and artifacts. Do not place `.env` files or private keys in sources intended for ingestion or release notes.

## Human Review

Model responses, actions, patches, ingestion candidates, requirements, and crosslinks remain reviewable artifacts. Reuse explicit delegation within its agreed limits. Seek human review for material decisions outside that scope.

## Development recovery

With an approved recovery outcome, the agent can independently run bounded
interruptions, repair failures and start fresh attempts on disposable,
owned, isolated development fixtures with synthetic data. Retain failed
evidence and reconcile exact resources before retrying. Request independent
review for a changed plan. Do not ask the operator to repeat the same decision
for each case. Persistent preview work must preserve data. Rehearse faults
and restoration on an isolated copy. Staging follows its controlled recovery
procedure. Production requires explicit operational authorization.

Use `karakana campaign recovery SNAPSHOT.json` in the project controller.
Supply a private JSON object containing the following observed facts.

- `environment` is `disposable`, `preview`, `staging` or `production`.
- `action` is `observe`, `restart`, `interrupt` or `restore`.
- `plan` and `reviewed_plan` are lowercase SHA-256 digests of the exact plan
  and its independently reviewed copy.
- `owned`, `isolated`, `synthetic`, `bounded`, `fresh`, `reconciled`,
  `preserve_data`, `recovery_ready` and `delegated` are booleans.

Exit 0 means continue within existing delegation. Exit 2 reports the next
required action and exit 1 rejects malformed input. This evaluator grants no
authority, executes no command and cannot authenticate a caller. Never use
self-declared facts as proof. Verify the actual owner, independent review,
authority, resources, clock and register at the point of use. Existing
execution gates for external services, publishing and deployment still apply.
