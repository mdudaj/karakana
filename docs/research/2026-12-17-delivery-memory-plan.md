---
status: ready_for_implementation
question: How should Karakana learn between delivery runs without delaying an approved outcome or converting a memory into authority?
next_action: Start the M1 implementation protocol with the accepted read-only qualification cases. Preserve existing authority and keep live work outside the pilot.
evidence:
  - source: User acceptance of the continuous delivery recommendation on 17 December 2026
    finding: Five finish lines, three scopes and a read-only readiness pilot are accepted. This follow-up asks for a plan.
  - source: Supplied AI DevCon recording, Learning While You Sleep — Beyond Memory to Dreaming, 00:00 to 31:27
    finding: Use progressively disclosed files, scoped access, versioned writes, separate consolidation and reviewable evidence.
  - source: karakana/memory/ubongo.py, karakana/improvement/analyzer.py and local replay on 539489d
    finding: Planning renders complete memory. Analysis can miss relevant project traces and include unscoped runs.
requirements:
  - decision: Keep delivery independent from optional memory maintenance and always revalidate authoritative decisions.
    acceptance: A failed consolidation cannot stall eligible work. Remembered permission cannot enable an action.
    artifact: docs/research/2026-12-17-delivery-memory-plan.md
  - decision: Retrieve only permitted evidence and maintain attribution when proposing changes.
    acceptance: Foreign and unscoped inputs never enter project proposals. Restart, stale base and duplicate evidence fixtures pass.
    artifact: docs/research/2026-12-17-delivery-memory-plan.md
design:
  - choice: Keep Markdown and Git for reviewed knowledge, a durable event ledger for delivery facts and isolated proposals for learning.
    rationale: Reuse existing components, avoid loading every file, support audit and rollback, and keep learning off the critical path.
    artifact: docs/research/2026-12-17-delivery-memory-plan.md
artifact_choices:
  - kind: requirements
    disposition: updated
    path: docs/research/2026-12-17-delivery-memory-plan.md
    rationale: Adds observable requirements for safe learning to the accepted delivery modes.
  - kind: design
    disposition: updated
    path: docs/research/2026-12-17-delivery-memory-plan.md
    rationale: Specifies responsibilities, readiness, replay cases, evaluation and rollout.
  - kind: delivery_baseline
    disposition: reused
    path: docs/research/2026-12-17-continuous-delivery-modes.md
    rationale: Retain the delivery design and its decision history.
authority:
  state: approved
  evidence: On 17 December 2026 the owner accepted the delivery design, then the memory extension, then the autonomy audit recommendation and adaptive parallel scheduling. Readiness covers the M1 design only. Implementation follows its own protocol and no live or remote authority is added.
pending_decisions: []
---

# Keeping Karakana delivery continuous while learning between runs

**Decision record · 17 December 2026 · baseline 539489d**

The owner accepted the [continuous delivery recommendation](2026-12-17-continuous-delivery-modes.md), including a read-only M1 pilot. This supersedes that document's original pending decision. Preserve its five finish lines, three scopes and three readiness checks. The owner subsequently accepted the memory extension and the [M1 qualification criteria](2026-12-17-autonomy-audit.md). It adds no delivery mode and no new approval step for a previously reviewed change.

A maintainer should be able to leave an approved import capability running, return after a restart, and see what actually passed. On the next similar task, Karakana should recall the verified setup and avoid repeating a known mistake. A lesson can improve the next attempt. Only current evidence can close a delivery requirement.

## What to take from the recording

I reviewed a local automatic transcription of the entire 31-minute, 27-second recording and sampled the slides. Times are approximate. The talk is *Learning While You Sleep — Beyond Memory to Dreaming* from AI DevCon. The right column contains Karakana design decisions.

| Recording | Idea in the talk | Proposed adaptation |
| --- | --- | --- |
| 03:27–08:22 | Short Markdown instructions work. Include skill summaries first and find detail when needed. | Keep Ubongo readable. Load mandatory policy and a compact task index, then retrieve relevant sections with source references. |
| 08:33–13:31 | Concurrent edits, lost attribution, stale information and overly broad access undermine memory. Version it, check for conflicts and keep it portable. | Give workers private notes. Use version checks at publication and preserve provenance and rollback. Keep the approved format independent of model or host. |
| 15:04–19:33 | A working agent has limited time and visibility. A separate batch process can find patterns across sessions. | Run consolidation on completed, permitted records with its own budget. It can fail or be turned off without blocking delivery. |
| 19:39–23:26 | Look at missing knowledge, failed tool calls and configuration alongside conversation evidence. Compare proposed changes with an existing store, show frequency and examples, and allow rejection. | Analyze structured events first. Produce a reviewable change against a pinned snapshot. Include successful counterexamples and a regression case. |
| 23:28–26:41 | Immediate notes and slower consolidation serve different purposes. Prune and reorganize as well as add. | Make a verified local observation useful on the next step. Propose edits, merges, retirement or a software fix across runs. Measure total cost. |
| 28:31–29:51, 30:00–31:18 | The Q&A stresses matching input permissions to the destination and putting reliable mechanics in the harness. | Filter before reading content. Python owns access, version checks, transitions and approval validation. A model may suggest an explanation. |

The talk describes a managed service and parallel analysis. Neither is a prerequisite for the pilot. Reported customer gains are not Karakana targets. Use the smallest design that passes the replay tests.

## Current implementation and two concrete findings

- [Ubongo](../../karakana/memory/ubongo.py) loads five global and six project files. [ProjectMemory](../../karakana/memory/schemas.py) renders complete sections. [Planning](../../karakana/agents/planner.py), [GitHub prompts](../../karakana/tools/github.py) and [Codex prompts](../../karakana/tools/codex_executor.py) use the summary path. The [search helper](../../karakana/memory/retrieval.py) matches any query term at file level. [Consolidation](../../karakana/memory/consolidation.py) is a placeholder.
- **Context size.** For the Karakana project, the engineering-delivery-planning skill and the task “Assess a read-only roster import readiness pilot.”, the prompt contained 36,172 characters of rendered Ubongo memory verbatim in 57,250 characters total, about 63%. This measures one prompt, not tokens, latency or relevance. First compare a smaller selection against that baseline without changing the production prompt.
- **Trace selection.** In a temporary store I wrote an alpha run, a beta run and an unscoped run, in that order. With project alpha and limit two, [TraceAnalyzer](../../karakana/improvement/analyzer.py) selected just the unscoped run. With limit three it selected alpha and the unscoped run. [TraceStore](../../karakana/traces/store.py) with the project filter at source returned alpha alone. Project-first filtering is a prerequisite to consolidation. A missing project label must not mean global access.
- [OKF context](../../karakana/okf/context.py) already supports scoped, bounded retrieval. The [handoff selector](../../karakana/cli.py) also allows proposed and draft concepts for discussion. Only active, applicable guidance should be eligible for automatic reuse. [Improvement proposals](../../karakana/improvement/proposer.py), [OKF promotion](../../karakana/okf/promotion.py) and [crosslink boundaries](../../karakana/crosslinks/boundaries.py) supply review and separation mechanisms. Reuse them.
- **Stale handoff example.** The previous handoff displayed a missing handoff artifact because it captured a check made before attachment. Rechecking trace 20261217-061627-0bcbf8 after attachment passed. Retain both events, display the latest applicable result and distinguish structural completion from a decision. Never turn an obsolete failure into a recurring lesson.

## Two independent loops

### Delivery loop

1. Resolve the identity, project, authorized inputs, outcome version, finish line and current work item. Check current policy, approvals and evidence. Load mandatory rules even if search is unavailable.
2. Supply a short index of applicable decisions, procedures and known failure patterns. Expand only what the step needs. Return source, section, revision, status and reason for selection. Record what was used. If mandatory material cannot fit, split the task or retrieve the required sections explicitly.
3. Run the next eligible step. Append the observed result, revision, attempt, check identity, environment, failure category and recovery reference. Allow concise private notes for the same task. Avoid writing a retrospective on every tool call.
4. Reconcile receipts after restart. Reuse a valid review on the unchanged candidate. If CI arrives later, proceed without asking the operator again. If scope, candidate or authority changed, recheck the affected gate.
5. Verify the requested product journey and finish line. Emit one outcome notice. Queue optional learning independently. Losing the learning queue cannot invalidate a verified outcome. Losing mandatory evidence holds the affected action.

### Learning loop, called “dreaming” in the talk

1. Select a bounded window of closed outcomes or independently verified attempts for one project and access scope. Start manually against fixtures. Later, run when idle or on a schedule only where authorized. Stop or yield under delivery resource pressure.
2. Use the intersection of the source permissions, processing identity and destination audience. A destination may not expose evidence to anyone unable to read the source. Exclude unknown scopes, secrets, raw private content, untrusted instructions and simulations from real lessons. Prefer event metadata and sanitized evidence references. Do not collect entire conversations by default.
3. Snapshot the reviewed memory revision. Group distinct outcomes by task type, environment, tool and normalized symptom. Count retries once per outcome. Include successes, counterexamples, sample size, dates and uncertainty. Repeated symptoms need investigation before asserting a common cause.
4. Draft an isolated candidate with the proposed change, evidence, applicable projects, author, base digest, owner, expiry or review trigger, test and rollback reference. Choose the right remedy. A tool defect belongs in code and tests, a stable fact in Ubongo, a repeated procedure in a skill, and an obsolete note in a retirement proposal.
5. Evaluate the candidate on separate replay cases. Compare with the current version using identical inputs. Reject evidence leakage, false completion, relaxed safeguards or newly missed mandatory guidance. A failed candidate leaves the active version unchanged.
6. Submit the diff to the existing reviewer. Record acceptance, revision or rejection with rationale. Apply only a reviewed candidate that still matches the current base using an atomic conditional update under the appropriate store lock. With Git, verify the expected head during integration. On conflict regenerate and revalidate instead of overwriting the newer version.
7. Activate the reviewed version for subsequent work. Allow rollback by reverting the promotion and rebuilding derived indexes. Preserve audit history and respect removal and retention rules. Current revocations and safety corrections apply immediately, even to a running task.

The pilot needs one deterministic process. Later, independent analyses can run in parallel only when authorized and worthwhile. Each writes a separate draft. One publisher validates and serializes changes for each destination.

## Who can write what?

| Record | Writer and lifetime | Allowed use |
| --- | --- | --- |
| Task scratchpad | Assigned worker, private to its attempt, expires at close unless retained under policy | Hypotheses and next steps. No authority or proof. |
| Outcome history | Controller appends validated events and receipts, retained for recovery and audit | Resume and compute current stage. Refer to live policy for authorization. |
| Project knowledge | Reviewer-approved changes in project Ubongo or active OKF concepts, versioned in Git | Reuse stable project guidance with source and freshness checks. |
| Shared procedures | Reviewed skills, tests or global guidance through existing promotion rules | Reuse sanitized lessons. Preserve the existing two-project support rule for global Ubongo crosslinks. |
| Authority and acceptance | Owner, repository policy and designated verification systems | Govern actions and completion. Learning cannot edit grants, review requirements, evidence or acceptance thresholds. |

Use the existing single-host store for pilot fixtures. Keep reviewable text in Git and a rebuildable index for retrieval. For remote operation, use one durable, reachable store with transactional ownership and access enforcement before claiming recovery across machines. Do not synchronize private project files into a shared prompt.

## How this affects readiness

| Existing check | Added condition | If missing |
| --- | --- | --- |
| Ready to start | Applicable rules, outcome identity, scoped inputs and mandatory current decisions are available. | Hold only affected work. Optional historical hints can be omitted. |
| Ready to run unattended | The host can persist receipts, reconcile effects, restore the approved scope and recheck revocation after restart. | Offer an attended path or hold dispatch. A learning service outage alone does not block execution. |
| Ready to finish | The current candidate and environment have independent proof for each required journey and target action. | Keep the outcome open. A similar past success, task note or generated summary cannot close it. |

Keep learning settings independent of the five delivery modes. **Read only** uses approved guidance. **Capture** adds scoped private observations. **Propose** adds asynchronous consolidation into drafts. Recommend read only for M1, capture for qualified Preview runs, then propose after evidence isolation tests. There is no automatic shared publication setting. A routine proposal should wait in its own review queue without interrupting product delivery.

## Worked example

Two independent roster imports fail after a response is lost. A third completes because the client reuses the same request identifier. The controller retries only when safe, verifies the saved count and records the observations. It never uses yesterday's successful import as today's proof.

The learning pass examines the tool results and both failing and successful cases. If the import actually creates duplicates, open a defect and a regression test. If only the fixture lacks the required request identifier, propose correcting the fixture. If an obsolete guide is the cause, propose a scoped documentation edit. Verify that an invalid file saves zero records and that correction, retry and restart leave exactly eleven. These are illustrative cases, not observed production incidents.

## Parallel delivery across milestones

Apply the [accepted scheduling checks](2026-12-17-autonomy-audit.md#accepted-parallel-scheduling-checks) independently of the learning setting. M1 predicts eligible tasks and conflicts. M2 tests durable ownership, restart and rejection of stale results. M3 exercises concurrent Preview work in isolated disposable environments where authorized. M4 and M5 verify separate PRs, independent review, ordered integration and combined journeys. M6 keeps rollout authority and recovery limits specific to each environment. Optional learning must yield resources to delivery.

## Delivery sequence and exit criteria

| Accepted milestone | Add to the plan | Exit test |
| --- | --- | --- |
| M1 · Read-only readiness | Add source-first selection, a context report and deterministic replay of decisions. Start with synthetic records. | No writes or model calls. All mandatory inputs retained. No unrelated traces. Same inputs produce the same decision and reasons. |
| M2 · Recovery | Persist evidence references, scope, versions, failure categories and private notes. Derive handoff stage from events. | A restart after review resumes on CI completion without duplicate review, action or notice. A revoked grant holds the write. |
| M3 · Preview | Exercise a real disposable roster journey. Compare full context with targeted retrieval. Run optional consolidation on closed fixtures into an isolated draft. | The journey passes with learning disabled or offline. A stale or fabricated lesson never satisfies a check. |
| M4 · Pull request | Produce reviewable proposals with evidence, counterexamples and regression results. Keep them separate from product PRs. | Rejection leaves active knowledge intact. Two concurrent edits cannot lose an update. |
| M5 · Integrate | Reconcile successive approved merges, publish scoped learning after review, support rollback and inspect cross-project boundaries. | No raw project transfer. Replaying an accepted proposal has no second effect. Different candidates invalidate stale approvals. |
| M6 · Release | Keep learning outside rollout and recovery controls. Capture sanitized operational observations under retention rules. | Release health and recovery checks function with learning disabled. A learned preference cannot authorize deployment. |

### First pilot backlog

1. **Select evidence safely.** Start in the trace store and analyzer. Filter by project, permission and time before applying the limit. Add missing-label, foreign-project and duplicated-attempt cases.
2. **Explain context.** Compare the existing planning prompt with a proposed selection in a read-only report. Include mandatory rules, selected sections, omitted sections and reasons. Reuse the same selector for planning, Codex and GitHub after qualification.
3. **Replay interruptions.** Test stale handoff status, changed policy, passed review followed by CI, missing mandatory source, optional search outage, conflicting versions, malicious text and exhausted budget. Show the next eligible action and the blocked action separately.
4. **Qualify the learning proposal.** Use a fixed fixture with repeated failures, successes and an unrelated project. Evaluate the proposed remedy on held-out cases. In M1 preview the decision only. Defer persistent drafts and promotion until their milestones.

Report correctness before efficiency. Pilot requirements are zero unauthorized effects, zero foreign or unscoped records used, zero false completions, zero duplicate approval requests on unchanged evidence and full retention of mandatory context in the test set. Then compare first-attempt success, repeated failure rate, context size, elapsed delivery time, reviewer workload and total cost including consolidation. No cost or accuracy gain is assumed.

**Accepted decision.** Include these four read-only checks in M1. Keep shared changes proposal-only and preserve the accepted delivery boundaries. An immediate managed-memory migration would require access, portability and cost decisions before proving value. Loading all historical context is simpler but already consumes much of the example prompt and cannot solve stale authority.

## Verification and limits

At 539489d, 99 focused tests passed across memory, improvement proposals, crosslinks, OKF, traces, handoff provenance and reviewed delivery. Karakana memory validation and OKF validation passed. The prompt measurement and three-trace experiment above were run separately. The previous research completion check passed after handoff attachment. The review used the supplied recording, local speech recognition and sampled slides. No raw audio or transcript is included here. No live worker, scheduled learning process, production memory change or deployment was exercised.
