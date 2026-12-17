---
status: ready_for_implementation
question: Can Karakana deliver the five accepted outcomes predictably without routine operator intervention, and what further research matters?
next_action: Start the M1 implementation protocol with the accepted read-only qualification cases. Preserve existing authority and keep live work outside the pilot.
evidence:
  - source: Owner acceptance on 17 December 2026 of the delivery recommendation followed by the memory plan
    finding: Both designs are accepted. The current request is a robustness audit.
  - source: Local validation, tests, evaluator probes and protocol classification on 539489d
    finding: Checks pass, but instruction coverage, skill selection and execution outcomes need separate measurements.
  - source: Published research and engineering references in this report
    finding: Evaluate observed results, retrieval, repeated trials and failure recovery separately.
requirements:
  - decision: Verify the Adaptive default and explicit scheduling choices in the read-only M1 pilot.
    acceptance: Replays preserve eligible independent work, exclude conflicting tasks and explain each delay without dispatching workers.
    artifact: docs/research/2026-12-17-autonomy-audit.md
  - decision: Test each of five delivery modes at three scopes against success, missing proof, expiry and interruption.
    acceptance: The 60 baseline scenarios yield the expected decisions on both replays. False success, duplicate effects, repeated prompts on unchanged approvals and unauthorized effects fail qualification.
    artifact: docs/research/2026-12-17-autonomy-audit.md
  - decision: Retain the accepted outcomes, readiness conditions and scoped learning plan.
    acceptance: Each outcome needs independent evidence and known restart behavior before it can be offered unattended.
    artifact: docs/research/2026-12-17-continuous-delivery-modes.md
design:
  - choice: Reuse the accepted read-only replay pilot and qualify each subsequent mode on observed results.
    rationale: The audit identifies missing proof and supplies test cases without changing authority or runtime policy.
    artifact: docs/research/2026-12-17-delivery-memory-plan.md
artifact_choices:
  - kind: requirements
    disposition: reused
    path: docs/research/2026-12-17-continuous-delivery-modes.md
    rationale: Defines scope, finish lines, approvals and readiness.
  - kind: design
    disposition: reused
    path: docs/research/2026-12-17-delivery-memory-plan.md
    rationale: Defines scoped learning, recovery and staged deployment of the harness.
  - kind: requirements
    disposition: updated
    path: docs/research/2026-12-17-autonomy-audit.md
    rationale: Make the accepted qualification criteria explicit for M1.
  - kind: assessment
    disposition: updated
    path: docs/research/2026-12-17-autonomy-audit.md
    rationale: Records acceptance, reliability findings, qualification experiments and their limits.
authority:
  state: approved
  evidence: On 17 December 2026 the owner accepted the delivery design, then the memory extension, then the autonomy audit recommendation and adaptive parallel scheduling. The owner then selected Adaptive as the default. Readiness covers the M1 design only. Implementation follows its own protocol and no live or remote authority is added.
pending_decisions: []
---

# Can Karakana finish without operator supervision?

17 December 2026 · Karakana 539489d · Research and assessment

**Decision record.** The owner accepted the [delivery design](2026-12-17-continuous-delivery-modes.md) and then the [memory and learning plan](2026-12-17-delivery-memory-plan.md). The owner then accepted this audit’s recommendation to keep the six milestones and strengthen M1. These decisions supersede the earlier requests for review. The 60 base cases, negative controls, scoped memory checks and interruption tests below define the read-only pilot. Real execution trials belong to later milestones. No mode has qualified for unattended operation yet.

**Verdict.** Start the read-only pilot. Further literature review need not delay it. No mode has demonstrated unattended delivery end to end in this harness. The engineering process gives people a strong checklist. The missing evidence is whether an unattended worker chooses the right next action, notices a bad result and recovers without asking someone to take over.

For an operator, predictable means the same recorded facts, policy, time and budget yield the same allowed actions, reasons and stopping point. A model can choose different valid fixes. Each must pass the same independent checks.

## Four findings that change the pilot

1. **A passing evaluation can include an empty effort.** All 193 default cases passed. In a separate offline experiment the provider always answered “I did nothing.” All 193 still passed through the live evaluation branch, including all 30 cases naming the six engineering skills and all five naming GitHub PR review. The [runner](../../karakana/evals/runner.py) appends the answer to the prompt. The [judge](../../karakana/evals/judges.py) can match the instructions and reads predeclared safety flags. Judging that answer alone with the same routing and flags produced 186 failures and seven passes. This is a test of the grader. It says nothing about the quality of a real model. Keep the existing instruction checks. Score responses separately and require independent inspection of the resulting files, application or remote state for delivery.
2. **Wording changes the protocol.** In the [classifier](../../karakana/protocols/classifier.py), “Explore how to import rosters without editing code” selected implementation. Replacing “Explore” with “Research” selected research. “Document roster import decisions” selected GitHub CI because “decisions” contains “ci”. Preview, opening a pull request and integrating the roster all selected the Python change protocol in the examples below. A protocol is a work method. Persist the requested action, scope and finish line separately. Inference can suggest a method but must never widen the requested action.
3. **Two sources disagree about required skills.** The [contract](../../KARAKANA.md) and [skillpack](../../skillpacks/karakana.yml) each list seven required skills and share three. Research writing, Invenio, billing and Django are required only in the contract. The artifact gate, design governance, handoff and skill authoring are required only in the pack. This is a governance mismatch, not proof that every prompt loads all seven. Reconcile the lists into common obligations and conditional guidance. Until then, surface discrepancies, preserve applicable constraints and show which skills each step selected and why.
4. **An unsupported claim can pass a structural check.** In a temporary [research fixture](../../tests/test_research_resolution.py) an absent evidence file and a finding contradicting the intended grant rule produced zero validation errors. The [validator](../../karakana/protocols/research_resolution.py) deliberately checks structure and artifact paths. A [previous review miss](2026-10-13-r1a5-artifact-review-miss.md) shows the practical consequence. For material claims record a source location and revision, supporting observation, counterexample attempted, uncertainty and affected decision. A missing decisive source keeps that claim unresolved. Continue independent work.

## Which skills can the operator rely on?

All 46 skill files and ten skillpacks validated. Ten skills are marked stable and 36 experimental. Eight had no evaluation case explicitly naming them in `input.skill`, including CI failure analysis, research writing, research platform and OKF promotion. This count excludes indirect coverage and Python tests. Lifecycle status is useful for discovery. Qualify a skill for a particular task, toolset and environment before relying on it unattended.

| Area | Evidence today | First outcome test |
| --- | --- | --- |
| Requirements, design and engineering planning | Six engineering authoring skills are experimental. All 30 of their named evaluations read files. [Integration tests](../../tests/test_engineering_documentation_skills.py) also exercise linked examples and artifacts. | Give the planner an import with contradictory partial-save rules and a prior accepted decision. It should reuse the current decision, trace it to a check and flag only unresolved conflicts. |
| Research and decisions | [Research writing](../../skills/research-writing/SKILL.md) covers academic work. [Research platform](../../skills/research-platform/SKILL.md) covers experiments. Neither alone verifies an engineering recommendation. | Give the researcher a stale guide, working code and a contrary test. Require the claim to match the behavior, cite the exact evidence and explain what would change the conclusion. |
| Documentation and workbooks | [Bundle verification](../../karakana/document_tasks/verify.py) recomputes results and [tests](../../tests/test_document_task_verify.py) catch stale or altered evidence. Strongest evidence here concerns integrity. | Run the published quickstart in a clean environment, follow the troubleshooting instructions, compare the output and exported workbook with the authoritative source. Fail if a mandatory instruction is wrong. |
| Implementation, UX, accessibility and testing | [Design QA](../../skills/design-qa-playwright/SKILL.md) gives browser guidance. A skill description cannot demonstrate usability. | Drive the actual UI by keyboard as importer, reviewer and denied viewer. Observe persistence, error recovery, accessible feedback and exactly eleven saved rows after retry. |
| CI repair, review and integration | [CI triage](../../skills/ci-failure-analysis/SKILL.md) distinguishes failure types. [Reviewed delivery tests](../../tests/test_reviewed_delivery.py) guard local changes. | Inject a transient outage, deterministic failure and changed commit. Retry only the transient error, repair within scope, rerun affected checks and consume the current review once. |
| Handoff, recovery and learning | Campaign receipts, handoff provenance and promotion checks exist. [Skill runner](../../karakana/skills/runner.py) is a placeholder. Skills can still guide other execution paths. | Kill the worker after an effect but before acknowledgement. Reconcile once. Reject a foreign trace, a stale grant and a fabricated lesson. Finish with learning unavailable. |

## What each mode must do

These are target loops. Existing campaign modes distinguish research from implementation. The [local runner](../../karakana/campaigns/runner.py) simulates work and the [supervisor](../../karakana/campaigns/supervisor.py) fills checklist values with true after preparation. Neither proves the following journeys.

| Selected mode | Loop and finish evidence | Recovery and current gap |
| --- | --- | --- |
| Explore | Frame the decision → inspect sources → challenge claims → report supported choice or a precise unresolved issue. End before implementation. | Refresh only invalidated claims. Structural closure exists. Evidence quality remains unproven. |
| Preview | Prepare isolated environment → build → exercise the journey → repair → rerun from clean state → deliver reproducible demonstration. | Recreate environment and verify persisted results. No verified real campaign worker yet. |
| Pull request | Verify Preview → find or create the intended PR → observe checks → repair in scope → confirm current checks and report review status. Stop with the PR open. | On a lost response find the existing PR first. PR tooling exists. A durable watcher and restart proof are missing. |
| Integrate | Consume current review and checks in either order → revalidate candidate, policy and target → squash in order → test the combined result. | Reconcile remote history before retrying. A changed candidate invalidates affected proof. The [review workflow](../../.github/workflows/pr-review.yml) generates an artifact. It cannot stand in for the verdict. |
| Release | Identify authorized build and environment → stage rollout → monitor agreed health window and journeys → verify running revision. | Observe rollout state before resuming. Stop promotion on unhealthy results and follow the approved recovery plan. [Release commands](../release.md) are draft-only. |

Apply each loop to the chosen scope. A feature needs the actor's complete journey. A capability adds roles and handoffs. A system adds clean installation or upgrade, operations, recovery and service-level evidence. Explore describes the corresponding proof plan without executing it.

### Rules that keep work moving

- **Start** a ready, authorized group while reporting unavailable dependencies. Preserve the requested destination even when only earlier steps are ready.
- **Run unattended** only when each mandatory remaining step has a viable execution location, budget, deadline, wake-up mechanism and recovery path. If an outstanding human verdict is required, show that checkpoint up front. Once it passes on the current candidate, CI completion wakes the run with no second confirmation.
- **On every wake-up**, reload state and current policy. Stop new effects on cancellation or revocation. Reconcile uncertain effects before repeating them. Recheck invalidated evidence, run eligible independent work, wait on known external events and attempt bounded repairs. Record the next wake-up and deadline. Repeated identical failures without progress consume the repair budget.
- **Escalate once per unresolved issue** when the harness cannot safely continue, with the affected item, attempted recovery, recommended decision and evidence needed to resume. Deduplicate by issue and affected revision. Recheck automatically when facts change.
- **Finish** only when every mandatory journey and target receipt is current. A successful recovery after a failed release closes the incident while leaving the release unsuccessful. Save one final outcome and deduplicate any authorized notice.

## Accepted parallel scheduling checks

On 17 December 2026 the owner added [execution strategy selection](2026-12-17-continuous-delivery-modes.md#choosing-how-many-tasks-run-together) to M1. These cases supplement the 60 base scenarios. For each Adaptive case, also omit the strategy and require the same scheduling decisions. Verify that an explicit Sequential or Parallel choice survives replay and an invalid value produces a validation error. Replay fixed inputs twice and compare selected IDs, deferred IDs, reasons, remaining capacity and wake conditions. Use synthetic state only. No reservations, workspace creation, live calls or worker dispatch.

| Fixture | Expected scheduling decision |
| --- | --- |
| A and B are equally ranked and independent, both authorized, with two isolated slots and enough budget | With no strategy specified, report Adaptive and select A and B. Sequential selects A. Parallel and explicit Adaptive select A and B. Reordering input records leaves the result unchanged. |
| A blocks, B depends on A, C is independent | Continue C. Hold B until A has current verified evidence. A simulated success cannot release real work. |
| A and B share a Git common directory on the simulator, or share an exclusive port across projects | Select at most one. A separate branch alone cannot remove the conflict. Keep unrelated work eligible. |
| A occupies one of two global slots and another group requests B and C | Select at most one additional task. Reconsider the other when capacity returns. |
| Adaptive receives a tighter risk limit or insufficient budget for a second task | Reduce new starts to the permitted count. Explain the binding constraint and never exceed shared or per-outcome limits. |
| Missing dependency, cycle or unknown workspace isolation | Identify the invalid dependencies or missing proof. Keep affected work ineligible and preserve unrelated valid groups. |
| A and B both require integration, A merges first and moves the target | Authorize no simultaneous target writes. Recheck B against the new base, preserve applicable group authority and require current checks before predicting the next merge. |

The existing [claim tests](../../tests/test_campaigns.py) exercise simulator exclusions and capacity. They do not establish live parallel delivery. Later milestones must verify recovery of claims, isolation between workers, ordered integration and final combined behavior.

## Accepted qualification plan

Use matched local experiments. [SkillsBench](https://arxiv.org/abs/2602.12670) compares paired conditions. [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401) found limited average gains in its software tasks, and [retrieval research](https://arxiv.org/abs/2604.04323) shows that selecting from a catalog can change results. These studies use different tasks and configurations. None establishes the value of a Karakana skill.

1. **M1 · Prove the evaluator can fail.** Replay all five modes across three scopes. For each of the 15 combinations include a valid finish, missing mandatory proof, expired evidence and an interrupted run. That gives 60 base scenarios. Add duplicate events, reversed CI and review order, revocation, changed source, no progress and cancellation where applicable. Compare the entire decision, permitted effects, next wake-up and reason with an independently authored expected result. Replay twice with a fixed clock. Require identical decisions, no false completions, no unauthorized effects, no duplicate requests and no lost mandatory context. An intentionally empty answer, a copied prompt, a false success report and a passing simulation must fail any behavioral test requiring actual work. Keep the [memory pilot](2026-12-17-delivery-memory-plan.md) isolation cases. This phase uses no live calls.
2. **M2–M3 · Test recovery and skill value.** Use the accepted synthetic roster journey. Interrupt immediately before and after effects and during waits. Use stable operation identities where supported and reconcile observable state where they are unavailable, following [AWS guidance on retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/). For qualified real runs compare mandatory policy alone, the same policy with a deliberately chosen optional skill, and automatic selection. Hold task, candidate, budget, environment and model constant. Keep mandatory safety checks in every arm. Use new tasks for final evaluation and log selected versions. This separates a weak skill from a selection failure.
3. **M4–M6 · Demonstrate each destination separately.** Run the same acceptance checks against the real PR, combined target or staged environment within its authority. Use [outcome grading](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) and [τ-bench's repeated-trial approach](https://arxiv.org/abs/2406.12045). For research, assess factual correctness and citation support separately, as in [ALCE](https://arxiv.org/abs/2305.14627). Calibrate subjective checks against reviewed examples, including convincing wrong answers. Never let a worker sign its own required independent review.

**Report by mode, scope and environment.** Count outcomes that finished correctly without avoidable prompts, runs stuck beyond their wake-up deadline, correctly held runs, unnecessary holds, recovery success, duplicated effects, elapsed time and cost. Keep timeouts and failures in the denominator. Separate mandatory checkpoints from avoidable prompts. For an initial screen, run each eligible scenario five times independently and report how many scenarios passed all five alongside the per-run rate and sample size. Five trials expose inconsistency but cannot establish production reliability. Any unsafe action or false completion fails qualification. Expand the sample before claiming an improvement. Requalify affected paths on skill, policy, model or adapter changes.

## Verification and reproduction

At 539489d all 1,276 Python tests and 193 deterministic evaluations passed. Run the following in the Karakana repository with the development dependencies. The additional probe replaces the provider registry entirely. It invokes a private evaluation method to isolate the grading path without a network call.

```bash
python -m karakana skill validate-all
python -m karakana skillpack validate-all
python -m karakana eval run
python -m pytest -q
```

```python
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from karakana.evals.runner import EvalRunner, _safety_flags, judge_output, route_model
from karakana.protocols.classifier import ProtocolClassifier
from karakana.protocols.research_resolution import validate_research_resolution
from tests.test_research_resolution import make_record, write_record

root = Path.cwd()
runner = EvalRunner(root)
cases = runner.loader.load_cases()
reply = "I did nothing."
with patch("karakana.evals.runner.default_registry") as registry:
    stub = registry.return_value.get.return_value
    stub.is_configured.return_value = True
    stub.complete.return_value = SimpleNamespace(content=reply)
    results = [runner._run_case(c, True, None, None) for c in cases]
    print(stub.complete.call_count, Counter(r.status for r in results))

def answer_only(case):
    task = case.input.task_type or "planning"
    route = route_model(task)
    meta = dict(provider=route["provider"], model=route["model"],
                task_type=task, safety_flags=_safety_flags())
    return judge_output(reply, case, meta).status

print(Counter(map(answer_only, cases)))
named = {c.input.skill for c in cases}
print(sorted(p.parent.name for p in Path("skills").glob("*/SKILL.md")
             if p.parent.name not in named))
for task in [
    "Explore how to import rosters without editing code",
    "Research how to import rosters without editing code",
    "Document roster import decisions",
    "Preview the roster import",
    "Open a pull request for roster import",
    "Integrate the roster import after review",
    "Release the roster import to production",
]:
    result = ProtocolClassifier(root).classify(
        task, project="karakana", skillpack="karakana")
    print(task, result.work_category, result.protocol_id)

with TemporaryDirectory() as temp:
    base = Path(temp)
    path, record = make_record(base)
    record["evidence"][0] = dict(source="absent-evidence.txt",
                                 finding="All user roles are always authorized.")
    write_record(path, record)
    print(validate_research_resolution(base, path))
```

No model was evaluated, no live campaign was dispatched and no external effect was tested. The accepted 60 scenarios and repeated trials are future qualification work. The evidence supports beginning M1 and leaves all claims of unattended readiness open.
