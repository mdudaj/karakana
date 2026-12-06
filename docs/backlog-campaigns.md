# Backlog campaigns

Use Codex Cloud for approved background research and implementation that can
run there. Discuss the scope and observable checks, get confirmation for the
exact work group, and designate one overall lead. The local simulator and
supervised fake-worker pilot exercise readiness and recovery without running
project commands or calling a live model.

## Choose where each task runs

In the task brief, record the execution location, why it fits, and what must
be available to verify the result. Classify separate steps when a task needs
both locations.

| Location | When it fits | What to record |
| --- | --- | --- |
| Codex Cloud | The authorized environment can access the expected repository revision, tools, dependencies and permitted evidence. Examples include source review, documentation and tests with portable fixtures. | Repository and expected commit, environment, permitted inputs, acceptance checks and named lead. |
| Local | The step needs an unpublished change, workstation tool, local service, hardware or data that must stay local. Run these approved steps in an attended session. | The local dependency, exact check or preparation step, and how the result is recorded. |
| Both in separate steps | Local preparation makes approved inputs available to a cloud reviewer, or cloud results feed a check that needs the workstation. | The order, owner and output of each step, and what makes the next step ready. |

A cloud-capable task stays held until its approved inputs and environment are
available. Record the missing prerequisite and owner. If submission is
uncertain, reconcile the cloud task list before retrying. For example, first
verify unpublished design commits and prepare review evidence locally, then
submit the review once the approved cloud environment can read both.

## Cloud execution for real work

1. The lead prepares a bounded task brief with project and group IDs, a unique
   task ID, dependencies, allowed actions, acceptance checks and approved
   evidence. Select an authorized Codex Cloud environment linked to the right
   repository. Use a remote-visible source branch and record the expected Git
   commit. Make required inputs available in approved references the worker can
   access. Local-only changes, credentials and workstation handoff paths cannot
   be assumed available in the cloud.
2. Recheck readiness and submit through Codex Cloud. The brief directs the
   worker to verify the expected base before work and to record blockers in the
   cloud task if the base or inputs differ. As soon as submission returns,
   record the cloud task ID or URL with its project, group, task, base and named
   lead in a lead-accessible work record that can be opened off the workstation.
   Link that record from the project handoff before moving on to the next task.
3. Workers keep progress, blockers, results and verification evidence in the
   cloud task record. The lead checks it for decisions and dependency release.
   Once all group acceptance checks pass, the team's designated reporter
   sends **one private completion notice** to the **named overall lead only**, using
   Dot when assigned. Include the group, result, evidence links and remaining
   review or integration action. The reporter records the delivered notice
   reference in the lead's off-device work record.
   Where the lead reads results directly in the cloud, use the lead's private
   review record as the completion handoff. The lead owns any wider summary.
4. After a disconnect, use the saved cloud references to check status and
   recover results. If the submit result was lost, look up recent cloud tasks
   by environment and match the unique task ID, repository and base before
   retrying. Record ambiguous dispatches or missing environments as held and
   let the lead resolve them. If notice delivery is uncertain, check the
   lead's off-device work record and private conversation before retrying.
   The designated reporter holds unresolved delivery and checks both places
   after any ambiguous send. Do not repeat the send until its outcome is known.

The lead can submit and recover approved work in the cloud interface or with
the Codex CLI. Put the unique task ID at the start of the brief and include it
in the title when the interface allows.

```bash
codex cloud exec --env "$CLOUD_ENV_ID" --branch "$SOURCE_BRANCH" "$TASK_BRIEF"
codex cloud status "$CLOUD_TASK_ID"
codex cloud list --env "$CLOUD_ENV_ID"
```

Submission is a live action within the approved scope. Review, integration
and deployment retain their existing approvals. See the
[Codex Cloud guide](https://learn.chatgpt.com/docs/cloud) and
[CLI reference](https://learn.chatgpt.com/docs/developer-commands?surface=cli#codex-cloud).

## Local simulation

### Choose a mode

- **Discussion and research** uses `"mode": "research"`. The lead selects
  evidence-gathering tasks and records a checklist for sources, findings
  and open decisions. The worker's permitted action is `assess`. Once
  every check passes, the lead's notice says the findings are ready for
  discussion.
- **Implementation** uses `"mode": "implementation"`. The lead selects the
  work group, its dependencies and the checks that prove delivery. It can
  use `assess`, `edit` and `test` within the approved scope. Once every
  check passes, the lead's notice says the group is ready for delivery review.

Both modes use the same detached runner and check readiness before work.
Each mode has its own sealed approval, even if task names are identical.
A research result can become input to a new implementation manifest.
The mode, task scope and checks in that manifest receive their own approval.
Older manifests retain their implementation mode and existing approvals.

From the Karakana harness root on a Unix workstation, prepare a JSON manifest
using workspace project IDs. Each repository should be a clean checkout. Use
tracked project-relative files. A backlog entry ID can lead a Markdown list
item, heading, or first table cell. A task may use a separate `backlog_id` when
several tasks implement one backlog item.

```json
{
  "workspace": "default",
  "mode": "implementation",
  "title": "Qualify two backlog checks together",
  "tasks": [
    {
      "id": "APP-01",
      "project": "app",
      "title": "Verify the export filter",
      "backlog": "docs/backlog.md",
      "evidence": ["docs/export-acceptance.md"],
      "actions": ["assess", "test"],
      "required_tools": ["git", "python3"],
      "resources": ["port:8000"],
      "checklist": {"filter": "Filtered export contains the expected records"}
    },
    {
      "id": "DOCS-02",
      "project": "project-docs",
      "title": "Check the review guide",
      "backlog": "docs/backlog.md",
      "actions": ["assess"],
      "checklist": {"owner": "The guide names the owner for each decision"}
    }
  ]
}
```

A task can specify `depends_on` with other task IDs from the same campaign.
The manifest order breaks ties among otherwise eligible tasks. In the
simulation, at most two tasks can claim work across campaigns. A physical Git
repository or shared resource can appear in only one active claim.

```bash
karakana campaign plan proposed.json
karakana campaign preflight CAMPAIGN_ID
karakana campaign approve CAMPAIGN_ID --digest EXACT_SHA256_FROM_PLAN
karakana campaign simulate CAMPAIGN_ID
karakana campaign status CAMPAIGN_ID
```

Planning pins the registered repository identity, Git base, selected backlog
entry and other evidence. Preflight checks each task's tools, scope and working
tree. Approval requires the exact digest and a clear readiness report. The
simulator checks the whole queued group before scheduling and rechecks each
claimed task immediately before the fake worker runs. A change in approved
scope requires a new manifest. Shared-resource contention leaves a task
queued for the next available slot.

To simulate a missed prerequisite, run the first simulation with
`--block-task APP-01`. The decision event appears in the saved inbox as soon as
the worker encounters the issue. Dependent tasks wait and independent approved
tasks can finish. Use `campaign status` from another terminal to read the inbox.
The simulator exits successfully when every simulated checklist passes, while
open decisions or queued claims yield a nonzero status. Completed research
reports `discussion_ready` and completed implementation reports
`delivery_review_ready`. The local inbox captures the corresponding notice. Results labeled
`simulation_complete` are evidence of the workflow test. Real task verification,
owner acceptance, publication and deployment use their established gates.

## Supervised pilot

On a Linux host with a running systemd user manager, start a newly approved
campaign as a transient service. The ordinary `status` command reads its
results and inbox from another session. A simulated blocker can be injected
with `--block-task` on `start`.

```bash
karakana campaign start CAMPAIGN_ID --seconds 300
karakana campaign status CAMPAIGN_ID
karakana campaign pause CAMPAIGN_ID
karakana campaign resume CAMPAIGN_ID
karakana campaign cancel CAMPAIGN_ID
```

Pause stops new work and lets already-claimed work finish. Resume continues
under the existing deadline. An expired budget requires an explicit new
`--seconds`. Cancellation stops the exact campaign's user service and
preserves evidence. A restart reads saved receipts first. It can retry an
interruption once, after the previous worker's liveness lock is released.

Runtime data lives beneath the ignored `.karakana/campaigns/` directory.
Each supervised attempt has its own receipt, worker log and pinned detached
Git worktree. The fake adapter skips checkout so it does not run repository
hooks or filters. Preserve attempt evidence during recovery. Remove retained
worktrees through ordinary reviewed maintenance after inspection.

Closing the launching terminal or chat does not stop the user service while
the host and user service manager remain available. Full logout and offline
execution depend on the selected host. Use the cloud workflow above for work
that needs to survive a workstation interruption.

## Completion notices from real teams

Issue scoped work after the lead agrees the group and checks. A manifest for
actual team work is a JSON list of project, id, title, mode and checklist
objects. Assign the team through the session's collaboration controls. The
issue command gives the group a durable checklist and does not launch work.
Use the simulator commands above independently for transport qualification.

```bash
karakana campaign issue groups.json
karakana campaign notices --project PROJECT --all
karakana campaign complete GROUP_ID evidence.json --project PROJECT --reviewed
karakana campaign notices --project PROJECT
karakana campaign notices --project PROJECT --markdown
karakana campaign notices --project PROJECT --details
```

Use an evidence JSON object mapping every checklist key to a local file. The
lead reviews the content before confirming completion. The command checks that
the files exist, fingerprints them, and records a persistent review-ready
local verified receipt. It requires all issued keys and preserves the first
reviewed receipt. The existing filesystem account permissions protect the
private local ledger of evidence paths and digests. Use `--details` with an
explicit project for trusted local inspection. Ordinary completion and notices
output omits those details. A verified receipt is distinct from private delivery;
the designated reporter follows the cloud workflow above for that step.

The project notice list is rendered by session handoff load and show and in workspace handoff files. A new
handoff also saves a minimal project-scoped snapshot. Loading an older detailed
snapshot projects it to that shape without changing historical files. Loading
the current project handoff adds later local completions. Saved historical
handoff files preserve their original snapshot. The workspace notice list is
available with `karakana campaign notices --project PROJECT`. These are local review notices
and do not grant acceptance, integration, deployment, or external delivery.
