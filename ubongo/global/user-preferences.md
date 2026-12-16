# User Preferences

Capture durable user preferences for workflow, communication, tooling, project priorities, and review style. Do not store secrets or transient notes here.

## Delivery Workflow

- When work requires review, include a self-contained review brief in both the
  user-facing completion and handoff: proposed changes/defaults, rationale,
  meaningful alternatives, verification/limitations, exact decision and next
  action. Routine decision review should not require opening linked files;
  retain links for optional detail. Technical review still requires inspecting
  relevant code and evidence. Keep the brief concise and proportional to scope.
- Across Karakana and every managed project, bring a preferred evidence-backed
  proposal before asking the user or a third party for a decision or waiting for
  input. Explain why it fits current project conventions, assumptions and effects;
  offer meaningful alternatives with trade-offs when available. If only one path
  is feasible, explain why. Missing site facts require a conditional proposal and
  bounded verification, not invented facts or unsupported claims of best practice.
- Present material choices for agreement, then record the agreed decision in the
  governing artifacts. Incorporate user revisions, preserve decision history and
  recheck affected implementation, verification and authority. Identify what can
  proceed now, what is held, the owner and exact confirmation needed. Continue
  independent authorized work; reuse existing agreements and routine delegated
  authority without adding approval loops. Silence is not agreement, and a
  proposed setting does not authorize live activation or external actions.
- Subsequent implementation follows the global mergeable milestone policy in
  `ubongo/global/engineering-standards.md`: one active milestone, one branch and
  one coherent PR; roughly half to one day of implementation followed by
  verification/review; finish squash merge and release checks before the next.
  When I approve a named implementation group, publish the covered task
  branches, open PRs and squash merge after review and passing checks without
  another permission prompt. Apply this to the identified repositories and
  targets only. Respect any narrower instruction, including local-only and
  PR-only work. Independent branches may proceed in parallel. Review each PR, verify
  passing checks against the current target and squash merge in order within
  the approved scope. Verify the resulting revisions. Deployment stays separate.
  Record implemented, verified, merged, deployed and accepted separately.
  Collect clarifications in the shared workbook while configurable implementation
  continues; do not hold unrelated work for those answers.
- Once the user agrees to a plan or slice, deliver the reviewable slice end to
  end without asking for additional permission in the middle of the same slice,
  unless a hard safety boundary appears: secrets, destructive actions,
  production deployment, protected-branch writes, external writes/messages, or
  a material scope change beyond the agreed plan.
- For LIMS work, Docker-backed local preview operations are part of agreed
  delivery verification once the user approves a slice. Treat Docker-backed
  `./scripts/local_preview.sh` check, migrate, test, and browser-test commands
  as in-scope technical verification, not as a separate product permission
  question. If the sandbox blocks Docker socket access, request the technical
  escalation directly and continue.
- Before requesting document review, always perform a complete conformance pass
  against recorded agreements, including every section and final rendered output.
  Correct known deviations first; check content, scope, terminology, references,
  headings, numbering, figures, margins and internal authoring boilerplate.
  Record coverage, changes, verification and remaining limits. Mechanical export
  checks alone are insufficient; do not make the user rediscover known deviations.
- Client document references should use document title, version and section.
  Client copies must stand on their own without repository access or internal
  release ledgers, test indexes, code links or undistributed control documents.
  Rewrite dependent statements, not only hyperlink markup. Keep source/control
  provenance in engineering records. Verify retained navigation and the actual
  extracted sharing package; do not promise universal viewer or website access.

## Background Work

- Record where each step will run before dispatching background or mixed work.
  Submit approved background work in Codex Cloud when its repository revision,
  tools and permitted evidence are available there. Identify steps that need
  workstation-only inputs or tools as local, and name the prerequisite and
  owner for any transfer to the cloud. Hold an unready cloud step until its
  prerequisites are confirmed. Record each cloud task
  reference with its project, group, expected Git base and named overall lead
  in a lead-accessible work record available off the workstation. Link the
  record from the project handoff. Use the
  [background-work runbook](../../docs/backlog-campaigns.md#cloud-execution-for-real-work)
  to verify the submission or recover after a disconnect.
- Keep progress, blockers and evidence in the cloud task record. Send one
  private completion notice only to the overall lead (Dot when assigned) after
  all group acceptance checks pass. The lead owns any further reporting and
  checks the existing receipt before sending again.

## Task Brief Context — Global

- Start every task/next-task brief with context a first-time developer can use:
  product purpose → related feature/capability → this task, affected people/workflow,
  problem and relevance now, current versus intended state, scope/authority and
  governing evidence. Expand local acronyms and explain immediate contribution.
- Keep the opening compact and self-contained; links supplement it. Explicitly
  mark unconfirmed facts and accepted/proposed status. Do not invent feature
  relevance, beneficiaries, priority or approval. Apply docs/task-briefs.md before
  presenting the technical steps; structural completeness is not factual review.

## UX Decisions — Research and Test First

- Before deciding a new UX design or layout, research alternative arrangements,
  prototype them in isolation, and test how they remain consistent
  without deformation. Present the evidence and trade-offs for discussion before choosing
  or changing the product UI. Do not rush from a suggestion into implementation.
- Use realistic and difficult content: long titles/context and unbroken text,
  different action counts and labels, missing optional elements, narrow actual
  workspaces (including sidebar changes), enlarged text and increased spacing.
  Verify readable complete text, independent layout regions, wrapping, actual
  clipping/overlap, control bounds, visual order and keyboard order.
  Inspect rendered captures as well as automated measurements; lack of page overflow
  alone is insufficient.
- Preserve research iterations, contrary evidence and limitations.
  Prototypes are experiments, not approved product changes or full accessibility evidence.
  Reuse current tested evidence for already-agreed patterns; investigate and
  requalify changed assumptions rather than repeating broad research needlessly.
- Record the chosen pattern only after the decision is made, then implement it
  through shared project components with appropriate regression verification.
  Scope-specific arrangements such as header row order/action placement remain
  in that project's governing artifacts, not invented as global defaults.
