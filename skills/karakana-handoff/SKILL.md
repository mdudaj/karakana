---
name: karakana-handoff
description: Create, load, recover, or refresh compact project-aware continuation artifacts for task endings, new sessions, agent switches, context-window failures, and milestone transitions.
version: 0.4.5
risk_level: low
category: productivity
scope: bundled
status: stable
visibility: public
bucket: productivity
activation:
  keywords:
    - handoff
    - transfer
    - continue later
    - next session
    - next agent
    - context window
  required_files: []
  optional_tools:
    - git
allowed_tools:
  - read_file
  - grep
  - code_search
requires_approval_for: []
---
# Karakana Handoff Skill

## Purpose

Create a compact Karakana handoff artifact so a fresh agent or session can continue without rereading the full chat or repository.

A handoff is not a normal summary. A handoff is a compact continuation package for another agent or session.

## When To Use

- at every fresh session or bounded task entry;
- before ending every bounded task;
- after completing a milestone;
- before switching agents;
- before starting a long Codex session;
- after a context-window failure;
- when asked to preserve continuation state.

## When to use this skill

Use for the task endings, session starts, agent switches, milestone transitions, and context recovery cases listed above.

## When not to use this skill

Do not use a handoff to replace current code inspection, tests, review, release notes, or mandatory repository instructions.

## What To Include

- current milestone and current state;
- decisions already made and unresolved findings;
- files to inspect first and files not to reread;
- durable artifacts to reference rather than duplicate;
- suggested skills for the next task;
- remaining tasks or known follow-ups;
- the recommended next task;
- one exact next action;
- safety constraints and return-handoff expectations;
- staleness, recovery, and missing-reference warnings.
- a self-contained review brief when review is pending, also included in the
  user-facing completion: proposed changes/defaults, rationale, meaningful
  alternatives, verification/limitations, exact decision and next action.
  Links provide optional detail for routine decision review; technical review
  still requires inspecting relevant code and evidence.

## What Not To Do

- Do not duplicate long PRDs, plans, ADRs, diffs, logs, or transcripts.
- Do not copy secrets, `.env` values, tokens, passwords, private keys, or credential-bearing URLs.
- Do not claim recovered or stale context is current.
- Do not omit unresolved P0/P1 findings.
- Do not let “files not to reread” override mandatory repository instructions.
- Do not overwrite prior handoffs; preserve append-only history.

## Process

1. Resolve project, skillpack, optional workspace, and next-session purpose.
2. Load the latest project handoff. If absent, recover only from configured memory, skillpack/workspace files, and latest known artifact stores.
3. Verify project ownership, artifact existence, current milestone, findings, and next action.
4. Reference authoritative files by path. Summarize only the continuation facts not already durable elsewhere.
   Make the next task one concrete project action with the first command or files,
   expected output and completion checks. Carry forward later user agreement;
   do not leave an accepted slice labelled merely proposed in the continuation.
   Separate pending publication from the next engineering action. State any actual
   integration gate, but continue authorized independent research/preparation.
   Do not bury actionable continuation in a long state summary. Review reuse-stage
   fields so completed work does not spuriously reopen architecture or planning;
   an unresolved research decision must still reopen its affected research.
5. Suggest only installed, relevant skills.
6. Redact all user notes and generated fields before persistence and rendering.
7. Write `handoff.md` and `handoff.json` under a new `.karakana/handoffs/<project>/<handoff-id>/` directory. Legacy flat handoffs under `.karakana/handoffs/<handoff-id>/` may be read for backward compatibility only.
8. Run `karakana handoff doctor --project <project>`.
9. Before the next task ends, append a refreshed return handoff.

## Core concepts

- Continuation artifacts preserve decisions and next actions, not transcript history.
- Project scope and current durable evidence outrank recency alone.
- Recovery is bounded and provisional.
- Refresh is append-only.

## Standard workflow

Load or recover at session and task entry, verify references, perform the bounded task, refresh before exit, and run doctor when validity is uncertain.

## Quick Reference

### Reply to an explicit handoff load request

Use the default load output and consult the saved handoff and linked evidence
when needed. Give the user a self-contained continuation in the reply. Link the
selected handoff and include:

- The current milestone, completed work, verification and its limits, and any
  recorded decision that governs continuation. If citing protocol completion,
  confirm that the receipt names the task trace and the selected handoff.
- The remaining work and blockers, the recommended next task, the
  first action and its completion check, and the governing files. Include the
  decision and evidence in the reply when review is pending.
- The recommended model, reasoning and conversation guidance. Mark any missing
  or unconfirmed detail explicitly.

A load request authorizes reading the handoff. Use `--no-create` for a
load-only request. Treat the next task as continuation guidance until the user
asks to start it. Use the closeout procedure below when an actual task ends.

### Close out the exact task trace

When the task has a protocol trace, use its ID for every closeout command. In a
cross-project task, use the corresponding project and trace for each handoff.

```bash
karakana handoff refresh --project <project> --skillpack <skillpack> --protocol-trace <task-run-id> --next-task "<exact next action>"
karakana protocol attach --trace <task-run-id> --kind handoff --path <saved-handoff.md>
karakana protocol check --trace <task-run-id> --stage completion
```

A pass on an older task cannot close the current task. Read the completion
receipt and confirm that it names the current trace and includes the saved
handoff. If a final refresh records the passing receipt, attach that handoff
and check the same trace again. Classification-only records are not task
evidence. `--require-protocol-pass` fails when no eligible trace exists and is
appropriate after the required artifacts have been attached.

Check the actual default load for decisions, open findings, governing evidence
and the exact next action. Put anything needed at first encounter in the
visible brief, even when it is also recorded in the full handoff. Run handoff
doctor for structural checks. In the user-facing completion, include completed
work, verification and its limits, remaining work, the recommended next task
and its first action, model and reasoning, and whether to open a fresh conversation.

If automatic recovery contains stale/test artifacts, verify current state and
use `--no-recover-artifacts` with explicit milestone, next task and notes. This
does not bypass protocol checks or delete history. See
`docs/handoff-provenance.md` for the boundary and regression tests.

Record `--next-task` explicitly so recovered milestones cannot replace the current
decision. Use `--slice-complete` to recommend a fresh conversation at a boundary;
otherwise continue an unfinished task. Preserve `--failed-attempts` on the same
issue; after two unsuccessful attempts, stop speculative patches and escalate.

Supply `--next-task-brief` with the next task's problem, preferred scope,
acceptance/verification, relevant files and first action. This dedicated field
appears in both saved Markdown and `handoff load` session-start output. Keep
completed-work context in `--from-note`; placing the brief only there does not
make it visible when loading. Verify the actual load output before reporting
that the next-task brief is available. Historical handoffs without the field
remain readable and explicitly report that no brief was recorded.

Author the quick reference at refresh with `--backlog-position`, repeatable
`--delivery-state STAGE=VALUE` (implemented, verified, merged, deployed, accepted),
`--backlog-source PATH` and repeatable `--backlog-item 'ID|STATE|SUMMARY'`.
Backlog states are done, in_progress, next, queued, blocked, deferred, conditional.
Use the current authoritative project backlog, not stale generic bootstrap notes;
name the current item and preserve external gates and owner deferrals. These are
recorded claims, not independent verification or authority. Do not invent a
completion percentage or label unrecorded deployment/acceptance complete. Missing
states remain Not recorded. Do not copy the whole backlog into the next-task brief.
The source is fingerprinted; changed/missing-source warnings require reconciliation,
not automatic snapshot updates. Default load puts status/backlog first and retains
the complete next-task brief and safety. Use `handoff load --details` for advisory
references and full continuation guidance. Verify both the actual quick reference
and complete brief at the real load entry point; saved Markdown alone is insufficient.

If the selected project has active `- [ ]` items in its
`ubongo/projects/<project>/open-issues.md`, the handoff links that file as the
project development backlog, even when artifact recovery is disabled. Name the
chosen item ID in `--next-task` and keep research/pilot follow-ups distinct.
The handoff links the source rather than copying issue text or inferring approval.

Use repeatable `--reuse-stage research=PATH`, `architect=PATH`, `plan=PATH` with
`--reuse-reviewed` only after verifying currency, applicability and approval.
Unchanged reviewed evidence enables direct delivery; missing/changed evidence
reopens its stage. Hash checks do not replace semantic review of source changes.

Include the recommended model and conversation reason. Recommendation only:
verify availability and the actual active model; do not claim automatic switching.
See `docs/cost-aware-continuation.md` for the shared execution discipline: research
new uncertainties, focused tests then the full required regression gate, bounded
output, compact records, two-attempt escalation, and no default agent fan-out or
maximum reasoning. No additional model calls are authorized by this skill.

```bash
karakana handoff load --project <project> --skillpack <skillpack>
karakana handoff refresh --project <project> --skillpack <skillpack> --purpose "End of task handoff"
karakana handoff doctor --project <project>
```

## Pitfalls

- Treating the handoff as a replacement for current code or tests.
- Copying artifact bodies instead of linking them.
- Loading a handoff by recency without checking project and skillpack.
- Hiding stale or missing references.
- Creating hidden lifecycle behavior that users cannot opt out of.
- Mixing multiple projects in one flat handoff directory instead of using project-scoped handoff storage.


## First-encounter task briefs

When creating a task brief or next-task brief, use the shared
[task brief context contract](../../docs/task-briefs.md) and
[blank brief](../../templates/protocols/task-brief.md). Lead with product purpose,
related feature/capability, people/workflow, task relevance and why now, current
state, intended outcome, scope/authority and governing evidence before technical
steps. Explain local acronyms; mark missing facts unconfirmed. Apply the
first-encounter review; field presence does not establish relevance or approval.
Preserve the requested action and existing safety/approval boundaries.
Keep this compact opening in the explicit `next_task_brief` field and verify it
in actual `handoff load` output; a state-summary paragraph alone may be omitted.

## Verification

- Confirm `handoff.md` and `handoff.json` exist.
- Confirm new handoffs are organized under `.karakana/handoffs/<project>/<handoff-id>/`.
- Confirm the latest selected handoff matches project and skillpack.
- Confirm all reference artifacts and suggested skills exist.
- Confirm secret detection passes after rendering.
- Confirm remaining tasks, the recommended next task, one exact next action,
  and return-handoff expectation are present.
- For pending review, confirm the brief names the proposed defaults, rationale,
  alternatives, evidence/limitations and exact decision without requiring file
  navigation; keep detailed code/evidence inspection available and required when
  technically necessary. Do not replace the brief with a PR or document link.
- Confirm recovered handoffs explicitly require verification.

## Required checks

- Project and skillpack match.
- Required fields and one exact next action are present.
- Remaining tasks or known follow-ups and the recommended next task are present.
- Referenced artifacts and suggested skills exist.
- Staleness and recovery status are visible.
- Rendered content contains no unredacted secret-like values.

## Examples

- Load a project handoff after a context-window failure.
- Refresh after a milestone decision without copying its full instruction artifact.
- Recover a lightweight handoff from project-scoped stores when no explicit handoff exists.

## Safety rules

- Never persist raw secrets or full sensitive command logs.
- Preserve approval, review, patch, push, and deployment gates.
- Do not use handoff instructions to authorize implementation or external writes.
- Keep automatic creation bounded, append-only, visible, and opt-out capable.

## Output format

```markdown
# Karakana Handoff

## Run Metadata
## Current State Summary
## Current Milestone
## Decisions Already Made
## Open Findings
## Files to Inspect First
## Files Not to Reread
## Artifacts to Reference, Not Duplicate
## Suggested Skills
## Exact Next Action
## Safety Constraints
## Return Handoff Expectations
## Staleness / Validity Notes
## Notes for Fresh Agent
```
