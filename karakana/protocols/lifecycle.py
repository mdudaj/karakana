"""Shared engineering guidance and artifact stage selection; no execution."""

from karakana.briefs import render_brief_guidance

CHECK_STAGES = {"pre-implementation", "completion"}
DELIVERY_OUTPUTS = {
    "change_summary", "verification_summary", "screenshot_or_render_evidence", "handoff",
}


def artifacts_for_stage(required: list[str], stage: str) -> tuple[list[str], list[str]]:
    if stage not in CHECK_STAGES:
        raise ValueError(f"Unknown protocol check stage: {stage}")
    unique = list(dict.fromkeys(required))
    deferred = [kind for kind in unique if stage == "pre-implementation" and kind in DELIVERY_OUTPUTS]
    return [kind for kind in unique if kind not in deferred], deferred


def render_recommendation_guidance() -> str:
    """Carry the same decision convention into task prompts and fresh sessions."""
    return """Before asking for a decision or waiting on user/third-party input,
present a preferred proposal grounded in current evidence and project conventions.
Explain rationale, assumptions, consequences and meaningful alternatives with trade-offs;
if only one feasible path exists, explain why. Do not invent alternatives or facts.
Missing site facts need a conditional recommendation and a bounded verification step.
State safe work now, affected blocked work, decision owner, exact confirmation and
governing artifact. Record agreement and later revisions in the governing artifacts;
preserve accepted history and revalidate affected checks and authority.
Reuse existing agreements and delegated routine authority without new approval loops.
User silence is not agreement. A recommendation is not authorization for external actions.
When work needs review, include a self-contained review brief in both the
user-facing completion and handoff: proposed changes/defaults, rationale,
meaningful alternatives, verification and limitations, exact decision and next action.
Links provide optional detail for routine decision review.
Technical review still requires inspecting relevant code and evidence."""


def render_delivery_guidance() -> str:
    """Integration instructions only. The caller must verify actual authority and evidence."""
    return """The single-milestone default permits parallel branch preparation for an explicitly
approved group of independent changes. Integrate sequentially, including across repositories.
Carry each authorized PR through review, passing checks
and squash merge. Record explicit group approval once with its source, named changes,
repositories, targets and allowed actions. Reuse it without asking again for covered
steps. User approval of a named implementation group includes publishing its task
branches, opening PRs and squash merging after review and passing checks for the
identified repositories and targets. Respect narrower instructions. Local-only
approval excludes GitHub writes. PR-only approval stops before merge. Planning,
assessment and standalone implementation requests grant no GitHub authority
by themselves. New scope, revoked authority or an unclear target holds the affected action.
For each PR, inspect the diff, resolve blocking findings and satisfy required reviews.
Delegate independent technical review to a separate reviewer agent while CI runs.
For GitHub Actions, supervise karakana github watch-ci in the background per run
with the expected SHA, event and a fixed timeout. Continue independent work.
Report job changes and periodic progress. Escalate CI failures or timeouts only
when intervention is needed. A passing run alone cannot authorize integration.
Reuse a verdict only for unchanged inputs. Fix in-scope findings and repeat affected
review. Escalate unresolved decisions, missing authority or exhausted reviewer
availability. Preserve mandatory human review and branch rules.
Verify passing checks on the current candidate and record any missing CI. Hold failures,
pending required checks and unresolved review requests. Integrate in order. Recheck
the head and target before each merge, repeat affected review and checks after changes,
pin the expected head and verify the merged revision. Record PR links, evidence and
blockers in the handoff. Deployment requires separate approval."""


def render_engineering_process() -> str:
    """Keep primary agent entrypoints aligned without duplicating skill bodies."""
    recommendation = render_recommendation_guidance().replace("\n", "\n  ")
    brief = render_brief_guidance().replace("\n", "\n  ")
    return f"""## Engineering Process

Follow the tailored lifecycle in docs/engineering-process.md when available.
- Orient: verify project, branch, handoff, request type, scope, risk and authority.
  Analysis/review requests do not authorize implementation or external writes.
- Define: state outcome, non-goals and observable acceptance criteria; link current requirements.
- Task brief context: {brief}
- Research/design: reuse verified current evidence; research only unresolved questions.
  Close research with chosen requirements and observable acceptance, design/method
  rationale, and governing artifact updates or reuse. Record consequential trade-offs,
  UX/accessibility, security, data and operational effects. Mark ready only when
  choices, artifacts and authority are settled; otherwise name the owner, exact
  decision/evidence gap and next action. Do not leave vague proposed choices.
- Recommend before escalating: {recommendation}
- Plan: name files, bounded steps, regression checks, approvals and applicable rollback.
  Before non-trivial implementation run protocol check --trace <id> --stage pre-implementation.
- Implement: small reviewable task-branch changes; reproduce bugs and add regression tests
  where feasible. Extend established abstractions. Replan when scope or evidence changes.
- Verify/validate: focused tests then the required broader gate; check actual user outcomes.
  Record commands, results, revision/environment, skipped checks and residual risk.
- Review: inspect the diff and acceptance evidence; resolve P0/P1 findings.
  Self-review is not independent review; required checks must pass before claiming completion.
- Integration: {render_delivery_guidance()}
- Release only when authorized: verify target, release, recovery and post-deploy behavior.
  Implemented, verified, merged, deployed and accepted are distinct states.
- Handoff: record remaining work, next exact action/model/conversation; protect repeated
  failures with tests/evals. Attach the handoff then run protocol check --trace <id> --stage completion.
  After two failed diagnostic attempts, stop speculation and replan.
For subsequent implementation, use one active milestone, one branch and one coherent PR.
Size work for roughly half to one day of implementation, then verification/review.
Finish the squash merge and release checks before starting the next milestone.
Record implemented, verified, merged, deployed and accepted separately, with evidence.
Collect clarifications in the shared workbook while configurable implementation continues.
Unresolved decisions hold only affected behavior or activation; use reversible defaults
within existing authority. Workbook comments do not authorize external actions.
Keep project boundaries intact; a cross-repository request completes each milestone
sequentially. These are delivery instructions, not an automatic merge/deploy controller.
Tailor to risk: small mechanical work needs a concise record, not a new PRD/ADR.
One artifact may cover several concerns only when its content genuinely covers them.
Artifact checks establish file presence; research closeouts also check required
structure and local references. Neither proves correctness, passing tests or approval.
Do not report unrun checks as passed, or treat a pre-implementation pass as completion.
"""
