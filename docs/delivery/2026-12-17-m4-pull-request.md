# M4 · Pull request delivery

Karakana helps operators obtain verified software without supervising routine steps. M3 proved a disposable roster journey. Operators still have to find a PR after a dropped response and distinguish a CI job that generates a review prompt from an actual review. This milestone takes one already published task branch and a trusted, verified Preview snapshot to a reviewable open PR. The operator requested delivery after M3. The approved implementation group covers the mdudaj/karakana task branch, PR and squash to main after review and checks. That integration is separate from the new PR command's authority.

## Requirements and acceptance

As a developer I want to run the same command after interruption, see the PR link, checks, review state and action needed, and avoid duplicate publication. As a memory reviewer I want to inspect evidence and reject a proposed change without touching current guidance.

| Requirement | Decision | Observable test |
| --- | --- | --- |
| Scoped admission | Bind repository, refs, evidence path and reviewer path to the M1 policy. Require current observed Preview results, CI names and grant. Local inspection by default. | Changing scope, missing proof, simulation, expired or withdrawn authority prevent publication. |
| Publication | Use M2 claim and intent before a single create. Look up the exact operation on the same repo and branch. | Lose the reply, restart and find one PR. An ambiguous or missing receipt after intent holds the write. |
| Monitoring | Recheck both refs, PR identity, committed evidence, current GitHub Actions results and review separately. Poll within a bounded wait. | Missing, pending, failed, ambiguous or stale results cannot close the outcome. Green checks with pending review finish PR mode once. Never merge. |
| Learning | Opt in separately. Verify scoped M3 outcomes and test a proposed retrieval change on separate cases. Keep immutable versions and a conditional local rejection record. | Reject another project, duplicates and stale edits. Show counterexamples and regressions. Product delivery and active guidance remain untouched. |

Use existing Typer conventions, concise plain lines and optional JSON. Name the affected check or hold and recovery action. Include the candidate, evidence link and review status. Never use color alone. No new web interface.

## Research and design decision

Reuse the [delivery modes](../research/2026-12-17-continuous-delivery-modes.md), [audit](../research/2026-12-17-autonomy-audit.md), [memory plan](../research/2026-12-17-delivery-memory-plan.md) and M2 SQLite journal. Inspect delivery/readiness.py, recovery.py, preview/controller.py, the improvement schemas and both PR workflows. GitHub's [pull request endpoints](https://docs.github.com/en/rest/pulls/pulls) support creating a PR from named branches. Use [gh api](https://cli.github.com/manual/gh_api) with JSON on stdin and [GraphQL](https://docs.github.com/en/graphql/reference/objects) for correlated reads. Restrict this pilot to GitHub.com, same-repository fresh branches and named Actions jobs. A single query limits round trips. Hold truncated or ambiguous results. A bounded local poll avoids a webhook service. See [GitHub API guidance](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api). The create endpoint takes branch names, so verify both tips before and after the write. A race can leave a PR for inspection. Never automatically close, update or repeat an uncertain write.

Ready for implementation. Work on this workstation, offline fixtures first. Add the adapter, monitor and CLI under karakana/campaigns/delivery, exercise recovery under a fake clock, then add isolated proposal checks, docs and examples. Run focused and full pytest, skill and memory validation and deterministic evaluations. Inspect the diff and exercise the authorized Karakana PR with current CI. Completion requires independent review, passing checks, pinned integration and verified handoff. No cloud dispatch, deployment, credential change, migration, editing other repositories or promotion. Revert the PR for rollback. Reconcile any existing remote PR before retrying through another tool.

## Operator guide

Run from the same trusted checkout and keep the same input and private journal on restart. Use a fresh, already pushed task branch with a local tracking ref for the target. The command never pushes Git refs. Install the candidate with `python -m pip install -e ".[dev]"`. For remote operations use an authenticated GitHub CLI with repository access. Do not put credentials in the input.

The [roster example](../examples/pr-roster.py) reads local Git refs, compares the installed Preview files with the candidate and runs the disposable app. It writes a one-hour input to standard output. Replace the example repo, title and reviewer path. Set `--evidence` to a nonempty committed file with your acceptance evidence and reproduction steps. The example assumes Karakana's two CI jobs. Use the [independent review procedure](2026-12-17-independent-review.md#host-procedure) for routine work. Name each implementing worker. Use `--human-review` for an explicit human-only path. Neither path sends GitHub messages.

```bash
mkdir -p .karakana
python docs/examples/pr-roster.py OWNER/REPO 'Verify roster recovery' --worker implementer > .karakana/pr.json
karakana delivery pr .karakana/pr.json
```

Inspect the repository, branch, target, revisions, evidence and check names. Only with publication authority, use the exact digest printed by the local command. Reuse the same file and command to resume a publication. To observe only, use the second command.

```bash
karakana delivery pr .karakana/pr.json --publish INPUT_DIGEST --watch 300
karakana delivery pr .karakana/pr.json --monitor --watch 300 --json
```

| Result | Exit | Meaning and recovery |
| --- | --- | --- |
| local | 0 | Local input is valid. No GitHub request or journal write. |
| waiting | 3 | A lease or CI is pending. Repeat with the same file. |
| repair | 1 | Inspect the named job. Monitor a rerun on the same head. Changed code needs fresh verification. |
| held | 2 | Check the reported input, scope, authorization or remote conflict. Inspect the existing PR and recovery journal before another write. |
| complete | 0 | The matching PR is open and all named checks passed. Review is informational here. Integration is separate. |

The default performs one pass. A watch polls about every 15 seconds for up to 3600 seconds plus in-flight request time. Temporary read errors can recover during that window. A started publication keeps its lease for up to 60 seconds. A restart can then reconcile a matching marker, head, base and evidence link. Absence after an uncertain write is inconclusive. Inspect `karakana delivery recovery history RUN` and the repository before resolving the intent. Never delete the journal or generate a fresh outcome to bypass a hold. A new observation invalidates cached CI first. Checks expire after at most two minutes. Use the PR command for live status. A completion notice is recorded once in the local journal.

### Adapter contract and limits

A trusted verifier can supply a JSON object containing `destination` and an [M1 snapshot](../examples/roster-readiness.json). See the example's `prepare` function for the exact fields. Bind the destination with `target.policy = digest(destination)`, the Git head and target SHA with `target.head` and `target.base`, and each observed task, Preview and journey result with the M1 binding. Scope grants to preview and publish, choose delegated technical or required human review, name the required checks and set mode to `pull-request`. Import no PR, review or CI receipts. Use trusted inputs only. Digests bind values and cannot authenticate their issuer. The input and local journal belong to the operator. Only the title, refs, evidence link, reviewer path and operation marker go to GitHub.

This pilot expects unique GitHub Actions check names from pull request workflows on the current commit. It checks the workflow creation time against the PR and holds ambiguity, including more than 100 check contexts. It does not discover branch protection, resolve review threads or determine merge eligibility. GitHub review reporting uses current-head human opinions and the repository verdict. A review in another channel is outside that report. CI repair requiring edits, existing unrelated PRs, target drift, new candidates and expired grants need reconciliation outside this command. There is no persistent background service.

### Separate learning review

```bash
karakana delivery preview --learning
karakana delivery proposal create RUN_ID
karakana delivery proposal show PROPOSAL_ID
karakana delivery proposal reject PROPOSAL_ID --reason insufficient-evidence
```

Use one to twenty distinct completed local roster runs. Creation verifies paired receipts, draft provenance, current guidance and candidate, then exercises topic changes and foreign context exclusion. Multiple runs still represent one synthetic scenario. Review the proposed instruction, evidence, limitations and regression results in the rendered Markdown. The proposal and decision are separate append-only journal events. Different versions coexist and concurrent decisions cannot overwrite each other. No proposal content enters a product PR, active memory or a completion gate. Learning stays off by default. For the later private, separately reviewed publication and rollback path see [M5](2026-12-17-m5-integration.md#private-guidance-publication).

### Verification

Run `python -m pytest -q tests/test_delivery_pr.py` for lost responses, restarts, scoped authority, transient failures, stale observations, review provenance, duplicate writes and concurrent proposal decisions. Run `python -m pytest -q` and `karakana eval run` before integration. For live qualification use only the approved branch, compare the reported number, revisions and job states directly with GitHub, then repeat monitoring and compare the single completion receipt.

The local qualification run used Python 3.14. All 1,442 tests passed, including 32 new M4 cases, with 193 deterministic evaluations passing. The initial packaging run lacked pip in the virtual environment. Installing it from a local wheel restored all three packaging tests. The existing OKF sibling-source warnings remain. This record covers local evidence. Consult the PR for current hosted checks and independent review.
