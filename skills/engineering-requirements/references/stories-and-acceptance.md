# Stories, criteria and verification

Use a story to describe actor, goal and benefit in a bounded user scenario. Keep
conversation/scope, dependencies and acceptance records visible; a sentence alone
cannot define all behavior. INVEST is a useful discussion heuristic, not proof that
all dependencies can be eliminated. Do not force stories on every maintenance task.

Give each criterion a persistent ID and a resolvable source requirement/story.
Record context, event and observable outcome; use Given/When/Then if helpful, not
as a mandatory syntax. Cover meaningful normal, failure and permission boundaries,
quality/accessibility constraints and examples needed to settle ambiguity. Record
measurement/threshold, verification method and owner; never manufacture agreement.

Keep three things separate:

- Criterion: what outcome must be observable, and under what conditions.
- Test case/UAT script: preconditions, steps, expected result and method/source.
- Test run: actual revision/environment/time/executor/result and evidence.

Use Not run, Blocked, Skipped, Fail or Pass accurately. A skipped or unexecuted case
is not a pass. Pass/Fail needs a real scoped observation; test success does not equal
business acceptance. Acceptance/review records identify the reviewer/role, source
revision, decision, time and evidence under the existing project process.

## Feature acceptance map

Record one row for each material acceptance condition. For a small change, the
same fields can fit in a short prose record.

| Criterion ID and outcome | Normal entry point or supported alternate | Role or fixture | Expected result | Run, result and evidence | Decision owner if open |
| --- | --- | --- | --- | --- | --- |
| IMPORT-01. Resubmit the same accepted input | Import confirmation | Authorized custodian and previously confirmed workbook | One original batch of requests. The replay identifies the earlier confirmation. | Not run. Link the revision, environment and observation after the test. | — |
| IMPORT-02. Reject an obsolete parent | Import confirmation | Workbook preview and parent changed before submission | Reject the batch with user feedback. No partial write or reserved references remain. | Not run. Verify the response and persisted state. | — |

Choose relevant failure cases before implementation. Cover legacy data when
supported inputs or previously stored records can differ. If a timeout leaves
the outcome uncertain, state what a retry can safely repeat and how a user finds
the original result. For a partial write, distinguish rollback from recovery and
verify the actual persisted state. For a concurrent request, verify the
invariant after both attempts. If a relevant check cannot run, record why, who
owns the gap and the condition needed to run it. Keep the review decision in its
existing governing artifact.

Example criterion: after a reviewer opens a derived record, its stable source ID and
full-source link remain visible. Whether the link resolves must be checked in the
actual recipient environment; a written expected outcome is not that observation.

For export use Stories/Acceptance/Test Cases/Test Runs and typed Links as applicable.
The native engine's identical criterion text in different owners does not merge
identity. Basis: [research/plan](../../../docs/skills/engineering-artifact-catalogue/PLAN.md),
S10–S13/S19; these are tailored local practices, not extra Scrum requirements.
