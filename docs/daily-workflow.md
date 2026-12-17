# Karakana Daily Workflow

## Start

```bash
karakana doctor
karakana workspace activate nimr
karakana workspace status
```

## Plan Work

```bash
karakana protocol start --task "Describe the intended change" --project billing --write-plan
karakana workspace plan --project billing --task "Review GePG callback issue"
karakana skill show requirements-elicitation
karakana skill show brainstorm-verbalized-sampling
karakana requirements prd --from-note "Describe the intended change" --project billing --skillpack billing
karakana requirements ready <req-id>
```

For ambiguous work, first produce a reviewed `Requirements Elicitation Result` using `requirements-elicitation`. Run `grill-with-docs` against relevant ADRs and project plans, and use `brainstorm-verbalized-sampling` when multiple valid paths remain. Pass the saved artifact to `requirements prd --from-file`; do not generate implementation issues until the material decisions are resolved.
For features with UX impact, requirements must describe intended behavior and look and feel. Default to task-specific best-practice research and fit the result into the existing project design system, including tokens, reusable components, states, accessibility, and responsive behavior.

Before starting a new product, portal, major UX refresh, or first implementation slice, create or reference a shell and design-system foundation. Record the app shell layout, route ownership, navigation groups, design tokens, reusable components, responsive behavior, accessibility rules, and visual evidence or mockups before generating implementation issues or editing screens.

## Move Toward Implementation

Decide the next bounded milestone from current evidence:

```bash
karakana milestone next --project <project> --skillpack <skillpack> --write-instructions
```

Review the generated `.karakana/milestones/<run-id>/next-milestone.md` before using its instruction artifact.

```bash
karakana action extract --from-response <response-file>
karakana codex handoff <action-run-id>
karakana codex capture-diff
karakana codex review-patch --diff <diff-path>
karakana patch gate --patch-run <patch-run-id>
```

Use `karakana protocol missing --trace <run-id>` and `karakana protocol attach --trace <run-id> --kind <artifact> --path <path>` to close required artifact gaps before handoff or patch gate enforcement.

## Local Review Loop

Patch apply and commit require `--write` to change the worktree or Git index.
Use `--stage` to include staging in the operation. During capture, the default
diff covers unstaged tracked edits. To review new files, stage them deliberately
and run `karakana codex capture-diff --include-staged` to capture the combined
changes against HEAD. Inspect `changes.diff` before committing.

The gate checks the recorded repository, base, patch metadata and exact diff.
Recapture and review legacy or changed patches. The selected skillpacks remain
bound to the patch. Missing bound profiles and blocked paths prevent writes.
For a strict protocol gate, capture with `--project <project> --source-task
<protocol-trace-id>` and run `patch gate` with `--require-protocol-pass`.
A trace from another task cannot substitute for a missing link.

A commit must match the reviewed diff. Resolve unrelated staging separately.
If Git rejects the commit, inspect the failure before retrying. A generated
Codex task edited after generation must be regenerated from the corrected source.
A failed explicit execution exits nonzero even if handoff files were created.
Do not work directly on `main`: create a task branch before editing, open a pull request for the completed work, and squash merge the PR after validation when integration is approved.

```bash
karakana patch apply --patch-run <patch-run-id>
karakana patch commit --patch-run <patch-run-id> --message "..."
```

## Learn Safely

```bash
karakana ingest file README.md --project karakana --classify
karakana crosslink scan --workspace nimr
```

Ingestion and crosslink workflows propose reviewable updates. They do not silently update memory or skills.
