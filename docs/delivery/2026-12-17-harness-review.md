# Karakana review repairs

Karakana turns project tasks into reviewed local changes. Operators need a
successful command to mean the intended work passed its checks. At 095edc5 a
documentation task tripped its own deployment warning and Git could commit
unreviewed content. The user approved repairs following the harness review.
This record covers the local fixes, without live model calls or deployment.

## Requirements and acceptance

As a maintainer I need the bytes and project rules I review to govern the
resulting write. As a returning operator I need accurate execution and
attention status. The review used disposable repositories and synthetic tasks.
The reproductions below define the regression cases and the implementation plan.

| Case | Inspect and change | Acceptance |
| --- | --- | --- |
| Commit scope | codex/patch, codex/reviewer and patch/commit | Bind a nonempty diff to its base and review. Reject changed content, extra staged files and unreviewed new files. |
| Policy | patch/gates, apply and commit | Preserve project and skillpack restrictions even with a high-risk override. |
| Protocol | cli patch gate and handoff trace eligibility | Strict checks fail for absent, unrelated or ineligible evidence and report the failure. |
| Execution | codex/handoff, executor, safety/codex and cli | Generated documentation tasks reach a mock runner. Reject actual deployment requests and edited tasks. Report failures to callers. |
| Staging | patch/commit | Dry runs and rejected requests preserve the real Git index. |
| Branch | patch/branch | Honor the base and report failed switches. |
| Risk | codex/reviewer and safety/patch | Ignore Git index headers while retaining OpenSearch detection. |
| Continuity | handoffs/store | A resolved request stays closed after a portable transfer between skillpacks. |

## Readiness and verification

The reviewed source, daily workflow, protocols and campaign guide define
the existing behavior. No new service, migration or UI is needed. Reuse the
existing receipts, Git and local storage. Start with the write boundaries,
then check the CLI and handoffs. Use real temporary repositories for Git state
and mock external execution so the tests exercise command boundaries safely.
Run focused pytest cases, full pytest, deterministic evals, skill, skillpack,
memory and handoff checks. Inspect the diff and record results and limits.
Revert the repair as a unit if needed. Retain legacy evidence for inspection.

## Delivery and evidence

The user explicitly approved all eight fixes in this review, branch publication,
a PR to mdudaj/karakana main, and squash merge after review and passing checks.
The base was 095edc5. Deployment is outside this group.

The implementation binds the capture, review and staged candidate with SHA-256
and checks HEAD. Git stages into a private candidate index. The policy check
reuses bound profiles. Strict trace lookup, generated task validation, branch
verification and current project notice selection now cover the other cases.
The local filesystem and repository hooks remain trusted. Recapture old patches
before writes. See the daily workflow for the updated operator steps.

Local verification on Python 3.14.4 with Typer 0.26.0 passed 1,276 tests
(`python -m pytest -q`), 193 deterministic evals (`karakana eval run`),
`skill validate-all`, `skillpack validate-all --strict`, `memory validate
--project karakana` and `git diff --check`. The new tests cover all eight rows.
Codex execution was mocked. Hosted checks and merge evidence belong to the PR.
