---
status: ready_for_implementation
question: How can Karakana keep delivering a usable feature, capability or system across sessions and pull requests without routine operator intervention?
next_action: Start the M1 implementation protocol with the accepted read-only qualification cases. Preserve existing authority and keep live work outside the pilot.
evidence:
  - source: karakana/campaigns/store.py and karakana/campaigns/runner.py
    finding: Scheduling and dependency claims are durable but successful worker outcomes are explicitly simulated.
  - source: karakana/protocols/checks.py and karakana/campaigns/completions.py
    finding: Artifact checks and local reviewer receipts provide useful provenance without executing an end-user journey.
  - source: docs/engineering-process.md and docs/backlog-campaigns.md
    finding: Group approval, effect boundaries, cloud dispatch and reviewer responsibilities already have documented owners.
requirements:
  - decision: Default new delivery plans to Adaptive scheduling independently of the delivery target. Respect explicit Sequential and Parallel selections.
    acceptance: Report a deterministic conflict-free selection bounded by dependencies, isolation, grants, capacity and budget. Integrate in order.
    artifact: docs/research/2026-12-17-continuous-delivery-modes.md
  - decision: Select a finish line and an outcome scope independently and reuse scoped approval until a material boundary changes.
    acceptance: A mode cannot silently expand permissions or report success with a missing required journey.
    artifact: docs/research/2026-12-17-continuous-delivery-modes.md
  - decision: Resume valid work from durable evidence after interruption.
    acceptance: Replaying a completed external action does not duplicate it and an unresolved decision holds only its dependants.
    artifact: docs/research/2026-12-17-continuous-delivery-modes.md
design:
  - choice: Extend campaign planning with a versioned outcome contract, event history and a deterministic readiness evaluator.
    rationale: Reuse existing preflight and claims while separating simulation from real evidence and preserving operator control.
    artifact: docs/research/2026-12-17-continuous-delivery-modes.md
artifact_choices:
  - kind: requirements
    disposition: updated
    path: docs/research/2026-12-17-continuous-delivery-modes.md
    rationale: The operating modes, readiness conditions and observable acceptance examples form the accepted requirements.
  - kind: design
    disposition: updated
    path: docs/research/2026-12-17-continuous-delivery-modes.md
    rationale: The transition rules, integration boundaries and pilot cases define the accepted design.
authority:
  state: approved
  evidence: On 17 December 2026 the owner accepted the delivery design, then the memory extension, then the autonomy audit recommendation and adaptive parallel scheduling. The owner then selected Adaptive as the default. Readiness covers the M1 design only. Implementation follows its own protocol and no live or remote authority is added.
pending_decisions: []
---

# Continuous delivery of usable outcomes in Karakana

**Accepted design · 17 December 2026 · reviewed revision 539489d**

A developer should be able to say “Let a coordinator import a roster, fix mistakes and verify the saved records” and leave Karakana to finish the approved work. The coordinator should get a working path through the product. The developer should get a reproducible demonstration, known limits and an exact record of where the work landed.

**Recommendation.** Give one outcome a durable identity across multiple small changes. Specify who benefits, what they must be able to do, where it must work and how to prove it. Choose the stopping point once. Keep moving through approved work while the evidence and authorization are current. After a required review passes, do not ask someone to approve the same action again.

## What exists and where it stops

| Current mechanism | Evidence and limitation | Improvement |
| --- | --- | --- |
| [Sealed campaign manifests](../../karakana/campaigns/manifest.py) and [preflight](../../karakana/campaigns/preflight.py) | Research and implementation restrict actions. Tasks pin Git bases, tools, backlog entries and evidence. One missing prerequisite prevents approval of the entire proposed group. | Separate the outcome from executable groups. Form a fully ready group before approval. Show deferred dependencies in the parent plan. |
| [Campaign store](../../karakana/campaigns/store.py), [runner](../../karakana/campaigns/runner.py) and [supervisor](../../karakana/campaigns/supervisor.py) | SQLite claims, two worker slots, dependency checks, deadlines and recovery exist. Both local transports manufacture simulated checklist results. A child currently depends on simulated_passed. | Retain the simulator. Add a separate real execution path that requires verified evidence before releasing dependants. |
| [Commands](../../karakana/campaigns/commands.py) and [group evidence](../../karakana/campaigns/completions.py) | Resume restarts supervision. Resolving a group attention item updates a different ledger. Neither is a validated transition from a task in needs_decision to runnable work. | Link a blocker to affected tasks, an owner, a resolution event and a repeatable readiness check. |
| [Requirements](../../karakana/requirements/readiness.py), [protocols](../../karakana/protocols/checks.py) and [milestones](../../karakana/milestones/decision.py) | Specification quality, artifact presence, structured research decisions and ranked recommendations answer different questions. None alone demonstrates working software. | Translate each mandatory journey into an executable acceptance check and require evidence from the final combined candidate. |
| [Codex execution](../../karakana/codex/executor.py), [GitHub client](../../karakana/tools/github_api.py) and [release process](../release.md) | Explicit local execution and PR creation exist. Release tooling is local and draft-only. [PR 65](https://github.com/mdudaj/karakana/pull/65) used external orchestration. The [review workflow](../../.github/workflows/pr-review.yml) produces a prompt. | Track dispatch, actual review verdict, required checks, merge and rollout as separate events. A successful prompt job cannot satisfy review. |
| [Session handoff](../../karakana/handoffs/quick_reference.py) | Delivery stages are human-readable recorded claims. The handoff after PR 65 contained the merge in prose while its quick reference still showed unrecorded stages. | Render status from verified events, preserving manual notes and distinguishing unobserved from failed. |

### Direct checks and contrary cases

I ran 127 focused tests against the reviewed revision covering campaigns, work groups, protocol checks, milestone decisions, release checks, reviewed delivery, workspace handoff and research resolution. All passed. I also used the fixtures in [test_campaigns.py](../../tests/test_campaigns.py) with temporary repositories, A2 depending on A1 and independent B1.

- A missing tool for A1 held all three before approval. After approval, an injected A1 blocker left A2 waiting while B1 finished in simulation. A second simulation with the injection removed left A1 in needs_decision.
- Moving the base of the A repository held both A tasks while B1 continued. An approved preceding merge will also move that base. Safe continuation needs a rule for expected advancement.
- A checklist requiring a nonexistent file still reached delivery_review_ready in simulation. This is expected simulator behavior and demonstrates why it cannot attest to usability.

These observations concern local behavior. No real cloud worker, live model, deployment or unattended reliability trial was run. The proposed modes and targets below are design choices.

## Operator choices

Choose **scope** and **finish line** separately. A small feature can go live. An entire system can stop at a local demonstration. Neither size nor mode grants permission. A developer can request any mode, and the applicable project authority determines which actions are available.

| Mode | Conditions to start | Evidence required to finish |
| --- | --- | --- |
| **Explore** | Bounded question, decision owner, permitted sources, time limit | Recommendation, evidence, alternatives, unknowns and next decision. No implementation claims. |
| **Preview** | Agreed outcome and exclusions, approved local edits and tests, clean isolated baseline, runnable fixtures, acceptance method, budget | A fresh environment starts the candidate and passes every required journey including recovery. Provide launch steps, sample inputs and demonstrable output. No publication. |
| **Pull request** | Preview prerequisites plus approved publication to named branch and repository, reachable CI, defined reviewer path and accessible evidence | Preview evidence, reviewable PR links and passing required checks on the current candidates. Show review status. Stop before merging. |
| **Integrate** | PR prerequisites plus named merge authority, target branches, review policy, required check names and ordered dependency plan | Satisfy required reviews and checks on each candidate. Squash in order. Verify each target revision and rerun the complete journey on the assembled result. |
| **Release** | Integrated candidate or authorized integration path, separate explicit environment and release authority, rollout plan, owner, monitoring thresholds, recovery plan and time window | Intended version running at the named target, user journey passed, health stable throughout the agreed window and recovery evidence recorded. Business acceptance remains separate unless explicitly required and observed. |

Offer Preview as the default for development with no remote authority. Recommend Integrate for a named approved delivery group. Preserve an explicitly requested higher target if it is held. State what can run now, what remains and who owns the gap. Never silently downgrade the requested result. Release may start from a previously verified immutable build without reopening development.

Choose an execution location for each step independently. Under [current guidance](../backlog-campaigns.md), real unattended background work uses an authorized cloud environment. Workstation-only dependencies are attended. A run claiming unattended readiness must have an available execution location for every mandatory step, including review and final demonstration. If a future human review is mandatory and pending, advertise a checkpoint. If it already passed for the same candidate, consume the verdict once.

### Choosing how many tasks run together

The owner accepted three execution strategies on 17 December 2026. The owner selected **Adaptive** as the default for new delivery plans, starting with M1. When the strategy is omitted, resolve it to Adaptive. Show the effective strategy in text and JSON. Preserve explicit choices through replay and resume. Reject unrecognized values. The strategy never changes the finish line or grants permission to run workers. M1 only predicts which tasks could run. The existing simulator and live execution policy stay unchanged.

| Strategy | Selection rule |
| --- | --- |
| Sequential | Select one eligible task at a time within the group. An existing active task occupies that slot. |
| Parallel | Fill the available approved slots with independent, compatible tasks. Leave conflicts waiting and explain why. |
| Adaptive | Recalculate concurrency after each event. Use parallel work where isolation, risk limits, capacity and remaining budget allow. Reduce concurrency when those constraints tighten. |

Persist the strategy separately from scope, finish line and learning settings. Each outcome keeps its own grants, limits and proof even when a group spans projects. One lead coordinates the group. Apply readiness to each task and check shared resources across groups. Dependencies need current evidence. In a stable order, prefer tasks that unblock more mandatory journeys, breaking ties by task ID within the group. Check each candidate against active work and tasks already selected in this pass. Report the selection, deferred tasks, reasons and events that would allow reconsideration. Unknown isolation holds the affected task.

The [local simulator](../../karakana/campaigns/store.py) has two slots and excludes tasks that share a Git common directory or a declared resource. Separate branches in linked worktrees still share that directory. The [group workflow](../engineering-process.md#delivering-an-approved-group) allows parallel preparation on isolated branches for explicitly approved independent work. Model the actual host constraints. For shared targets, keep one integration writer, merge in dependency order and revalidate affected successors. Verify the assembled outcome with independent review and send one authorized completion notice.

### What makes the outcome usable?

| Scope | Extra readiness | Minimum proof in addition to the selected mode |
| --- | --- | --- |
| Feature | One named actor, starting state, input, expected result, failure and retry behavior | Reach the entry point, complete the task and observe the result again after reload or restart. Verify invalid input, denial and recovery where applicable. |
| Capability | All mandatory journeys and roles, handoffs, interface contracts, dependencies, exclusions | Run the full chain across roles and components on compatible revisions. Test a broken handoff, safe retry and absence of duplicate or unauthorized effects. |
| System | Service inventory, version matrix, configuration, installation or upgrade path, operating limits, monitoring and recovery objectives | Start from a clean environment, run critical journeys across services, exercise failure and recovery, meet agreed workload limits and demonstrate the operator runbook. Include upgrade and restore where state exists. |

For a UI, exercise the actual browser with representative permissions, keyboard navigation and relevant screen sizes. For a CLI or API, invoke the installed interface in a fresh consumer environment. For nonfunctional requirements, record the agreed numerical threshold, workload and measurement method. A screenshot alone cannot establish persistence. A green component test cannot establish interoperability.

### Example outcome · roster import

A fictional coordinator uploads a synthetic roster, corrects a malformed row and confirms the saved count. A second authorized user sees the result. A viewer cannot import. A retry after a lost response must leave exactly one copy. Start with 10 valid rows and one invalid row. Choose the transaction behavior up front. In this example an invalid file saves zero rows, the corrected file saves 11, and retry and restart still show 11.

A feature covers import and correction. A capability adds reviewer visibility, access boundaries and audit history. A system adds clean installation, configuration, service recovery and restore. In Integrate mode, one PR may deliver import and another review visibility. After the first merges, record partial progress and start the next authorized slice. Only the combined revision passing the complete applicable journey closes the outcome. If review passes while CI is pending, wait and resume automatically. If CI passes on a different commit, keep the gate open.

## How the controller keeps moving

### 1. Check readiness at three points

**Ready to start** means at least one fully authorized group has all its inputs, dependencies, execution resources, permissions and checks available. **Ready to run unattended** means the remaining mandatory path has no known unresolvable dependency or outstanding human action and has viable monitoring, recovery and budget. **Ready to finish** requires fresh evidence for every mandatory journey and the requested target. No percentage overrides a missing hard requirement.

Return one row per requirement with expected condition, observed value, evidence, freshness, affected work, owner and next action. Use pass, wait, blocked, unknown or justified not-applicable. Unknown hard requirements hold affected actions. A pending CI run is a wait. A missing CI definition is a blocker. A failed test with an authorized repair path is work. Show all known decisions together before launch, each with a recommendation and consequence.

### 2. Approve the outcome once and protect its boundaries

Keep the current campaign modes for research and implementation. Add a separate versioned delivery record referencing those manifests. Include the outcome ID, scope, target mode, execution strategy, named changes, repositories and branches, included and excluded behavior, roles, review requirements, journeys, approved actions, execution locations, time and spend caps, allowed retries, expiry and revocation source. Require explicit live execution authority where applicable. Keep approval separate from the worker's editable plan.

Precompute the named change groups and dependency order. Permit only bounded subdivision or repair within those changes. Use the existing whole-group preflight and digest for each executable group. A future policy may derive fresh child manifests under a scoped grant. Today the simulator's approval is tied to the exact digest and cannot be reused as a live grant.

Record the base revision for every repository. After a verified authorized predecessor merges, validate ancestry, merged tree, included changes, inputs and policy before deriving a new child manifest. Preserve the old seal. Invalidate affected tests and candidate reviews. For unexpected drift, reconcile and revalidate first. If the change exceeds the grant or alters acceptance, hold that path. A new commit can require renewed technical review without reopening the owner's scope decision.

### 3. Run a durable loop

1. Read persisted events, reconcile running attempts and external effects, then check pause, cancellation, expiry, budget and target drift.
2. Select eligible unfinished slices using the recorded strategy. Enforce repository and resource locks, workspace isolation and applicable parallel execution authority.
3. Start in an isolated workspace. Store the exact input, revision, task and attempt identity. Run a baseline check, implement the smallest useful behavior, execute focused checks and verify the journey. A fresh session restores these facts and rechecks the baseline.
4. Repair within the approved scope. For repeated diagnostic failure follow the existing [two-attempt rule](../cost-aware-continuation.md). Change the diagnostic approach and use any approved review route before seeking a decision. Retry transient infrastructure failures separately with bounded backoff. Do not retry a negative permission decision.
5. Advance through only the selected publication, review, integration and release gates. Automatically wake on check completion, review, dependency recovery or a timer. Poll at a bounded interval when events are unavailable. Avoid per-stage messages.
6. After each result, traverse unfinished mandatory journeys again. If all pass, verify the final assembled candidate in the target environment. Otherwise choose eligible work. When nothing can advance, persist a wake condition or a precise blocker. A drained queue alone never means delivery.

Use one durable source of truth. Record each transition with project, outcome version, attempt, candidate revision or artifact hash, actor, time, result, evidence digest and invalidation reason. Each mandatory criterion links to an approved test or inspection method with observed and expected results. Workers cannot delete criteria, relax thresholds, change the review policy or mark their own unsupported claims as verified.

**Recovery.** Before submitting a worker, creating a PR, merging, deploying or notifying, persist an intent with a stable operation ID. Afterward persist the provider receipt. When the response is lost, look up the external state by ID and target before retrying. If the effect is confirmed, record it once. If absence is proven, retry only within policy. If ambiguous, hold the affected operation. Use leases and ownership checks so a stale worker cannot finalize an attempt. Local SQLite is appropriate for the single-host pilot. A disconnected laptop cannot be the only owner of a cloud run's state or wakeups.

**Interruption policy.** Automatically handle routine retries, ordinary in-scope repairs, context changes, CI waits, expected base advancement and previously satisfied approvals. Continue independent authorized work during a hold. Surface one consolidated request for an actual product choice, changed authority, unresolved external effect, essential missing environment, unapproved risk or exhausted budget. State the recommended action and the evidence needed to resume. Recheck on resolution and requeue only affected tasks. Pause prevents new claims, cancellation prevents new effects, and neither erases completed receipts. Send one final completion notice to the designated lead only through an authorized channel.

### 4. Preserve the distinction between review and authority

A mode sets a maximum destination. The actual action must also be permitted by the scoped approval and current repository or environment policy. Record whether the required reviewer is a human, an independent technical reviewer or an automated check permitted by policy. A generated prompt, the author's self-review and an independent verdict are different events. The [self-improvement skill](../../skills/karakana-self-improvement/SKILL.md) currently requires human review before merge. Obtain that verdict once for the actual candidate. Once valid, proceed without asking for another merge confirmation. A project that requires future human review cannot promise a fully unattended merge in advance.

## Research informing the proposal

- [Anthropic’s long-running agent experiments](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) identified premature completion and loss of context. Keep a durable behavior list, work incrementally and test the product end to end. This is an engineering case study, not a measured success rate for Karakana.
- [DORA on small batches](https://dora.dev/capabilities/working-in-small-batches/) supports short feedback cycles. Keep small PRs and move the operator's completion boundary to the whole journey.
- [OpenAI’s harness engineering report](https://openai.com/index/harness-engineering/) describes bootable worktrees, browser access and per-change observability. [Playwright guidance](https://playwright.dev/docs/best-practices) supports isolated checks of visible behavior. Make every pilot project provide repeatable setup, test data and a demonstration command.
- [OpenAI Symphony’s draft specification](https://github.com/openai/symphony/blob/main/SPEC.md) separates reconciliation, workspace management, dispatch and retries. [Temporal’s durable execution model](https://docs.temporal.io/durable-execution) separates transient failures, permanent failures and ordinary negative results. Borrow those distinctions without requiring a new service for the pilot.
- [GitHub branch protections](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) distinguish current checks and review policy. [Deployment environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) can impose further requirements. Read actual project settings at runtime and preserve stricter local policy.
- [Google SRE on canary releases](https://sre.google/workbook/canarying-releases/) informs progressive exposure, comparison and recovery. Choose workload-specific thresholds before release. Never assume rollback is safe for irreversible data operations.

## Implementation sequence and decision

**Recommended first increment.** Build a read-only readiness report and deterministic replay using a versioned fixture for the roster example. Extend the campaign package with a pure evaluator and a proposed `karakana delivery readiness` command. Reuse requirement checks, campaign input proofs, protocol checks and delivery stage labels. Return the same decisions in text and JSON. Add a proposed `delivery explain` view that names the next step, blocker, owner and evidence. These commands do not exist yet. No external effects, worker dispatch or policy changes belong in this increment.

| Pilot case | Required result |
| --- | --- |
| Preview runnable, merge authority absent | Identify permitted preview work. Keep requested integration held. |
| One missing tool in another independent group | Continue the approved ready group. Hold the incomplete group and its dependants. |
| All tasks marked done, missing journey or simulation only | Refuse completion. Name the missing proof. |
| Failed test followed by successful repair | Invalidate stale evidence and verify the repaired candidate. |
| Review and CI arrive in either order or twice | Exactly one eligible merge intent after both pass. No duplicate confirmation. |
| Head changes or approval revoked before write | Invalidate the affected gate. No stale write. |
| Approved predecessor moves the base | Recheck the successor, preserve the parent grant and record the new child seal. |
| Crash before and after each external effect | Reconcile from receipts. No duplicate PR, merge, deployment or notice. |
| Blocker resolved, budget exhausted or cancellation requested | Requeue after revalidation only when authority and budget remain. |
| Release health fails | Stop promotion, follow only the approved recovery plan and report the observed condition. |

**Next increments.** First prove Preview through a real disposable application and a fresh process restart. Then qualify authorized cloud execution and PR monitoring on one low-risk repository. Next prove two ordered integrations, including an expected base change, and a combined user journey. Only then evaluate separately authorized staged release with a recovery exercise. Each increment needs its own verification. Do not infer readiness for a later stage from a simulated pass.

Track elapsed time to the first usable demonstration and the requested target, avoidable operator prompts per outcome, time blocked by category, successful restarts, duplicated effects, false completions and cost per verified outcome. Establish a baseline on comparable tasks. For pilot acceptance require all mandatory journeys, zero false completions, zero duplicate or unauthorized effects and zero repeated requests for an unchanged passed approval. Compare against current practice before making a throughput claim.

A lighter alternative is an improved task template and handoff checklist. It is inexpensive but cannot wake a stopped worker. A managed workflow engine is appropriate if durable cross-host scheduling is immediately required and hosting, identity and operating capacity are already approved. Start with the existing harness and an explicit evaluator so these choices can be tested before adding infrastructure.

**Decision history.** The owner accepted the five finish lines and three scopes for a read-only pilot, with Preview as the first later executable target. The [memory extension](2026-12-17-delivery-memory-plan.md) and [autonomy audit](2026-12-17-autonomy-audit.md) subsequently added the accepted M1 qualification criteria. Keep existing grants and mandatory reviews intact. This research neither authorizes live execution nor changes the default workflow.

### Verification record

On 17 December 2026 I used Python 3.14.4 and Typer 0.26.0. Reproduce the focused suite from the repository root with Bash and the development dependencies.

```bash
python -m pytest -q tests/test_{campaign*,work_groups,protocol_checks,milestone_decision,release_checks,reviewed_delivery,workspace_handoff,research_resolution}.py
```

All 127 tests passed. All 19 local document links resolved. A separate illustrative readiness selector passed 114 headless browser assertions across the 15 combinations and missing prerequisites. The selector uses example inputs only. It does not test the proposed controller, verify grants or establish unattended readiness.
