# Backlog campaigns

Stage 1 is a local simulator for the approved group workflow. Discuss the scope
and observable checks, get one confirmation for the exact manifest, and test
how readiness and early decisions behave while work in other projects continues.
Future worker stages will provide supervised background execution and a private
notification channel. This simulator writes its inbox and state locally. It
does not run the approved project commands or launch model workers.

From the Karakana harness root on a Unix workstation, prepare a JSON manifest
using workspace project IDs. Each repository should be a clean checkout. Use
tracked project-relative files. A backlog entry ID can lead a Markdown list
item, heading, or first table cell. A task may use a separate `backlog_id` when
several tasks implement one backlog item.

```json
{
  "workspace": "default",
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
open decisions or queued claims yield a nonzero status. Results labeled
`simulation_complete` are evidence of the workflow test. Real task verification,
owner acceptance, publication and deployment use their established gates.

Runtime data lives beneath the ignored `.karakana/campaigns/` directory.
An interrupted active claim remains visible on reopen. Stage 1 preserves the
claim for inspection instead of guessing that its process is gone. Do not
delete active state as a recovery mechanism. Live process reconciliation and
external delivery receipts belong to the next worker stages.
