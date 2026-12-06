# Backlog campaigns

The approved group workflow has a local simulator and a supervised fake-worker pilot. Discuss the scope
and observable checks, get one confirmation for the exact manifest, and test
how readiness and early decisions behave while work in other projects continues.
The pilot saves its inbox and state locally. Its transient user service can
continue after the initiating command returns. Fake workers exercise the
workflow without running project commands or calling a live model.

## Choose a mode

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
execution depend on the selected host. Live model calls and private off-device
notifications are pilot work with their own approval.

## Completion notices from real teams

Issue scoped work after the lead agrees the group and checks. A manifest for
actual team work is a JSON list of project, id, title, mode and checklist
objects. Assign the team through the session's collaboration controls. The
issue command gives the group a durable checklist and does not launch work.
Use the simulator commands above independently for transport qualification.

```bash
karakana campaign issue groups.json
karakana campaign notices --all
karakana campaign complete GROUP_ID evidence.json --project PROJECT --reviewed
karakana campaign notices --project PROJECT
karakana campaign notices --markdown
```

Use an evidence JSON object mapping every checklist key to a local file. The
lead reviews the content before confirming completion. The command checks that
the files exist, fingerprints them, and records a persistent review-ready
notice. It requires all issued keys and preserves the first reviewed receipt.
Send the completion notice in the active conversation after recording it.

The project notice list is rendered by session handoff load and show and in workspace handoff files. A new
handoff also saves it as a portable snapshot. Loading an older handoff as the
current project handoff adds later local completions. Saved historical
handoff files preserve their original snapshot. The workspace notice list is
available with `karakana campaign notices`. These are local review notices
and do not grant acceptance, integration, deployment, or external delivery.
