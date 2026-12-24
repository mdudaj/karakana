# Karakana Command Reference

## project

Purpose: Prepare repository records.

Common commands:
```bash
karakana project init parcel --example
karakana project adopt --help
```

Safe default behavior: Preview proposed files.

Write/execute flags: --write creates new files

Example:
```bash
karakana project init parcel --example
```

## component

Purpose: Prepare an owned component contract.

Common commands:
```bash
karakana component init shipping --owner Fulfilment
```

Safe default behavior: Preview the contract and policy.

Write/execute flags: --write creates new files

Example:
```bash
karakana component init --help
```

## harness

Purpose: Inspect rules, enforce maps and diagnose delivery behavior.

Common commands:
```bash
karakana harness explain
karakana harness check --map repository.json
karakana harness maintain
karakana harness quality --map repository.json
karakana harness doctor --static
```

Safe default behavior: Map checks are static. Development checks run tests. Diagnosis creates local evidence.

Write/execute flags: --map selects a repository, --changed selects development checks

Example:
```bash
karakana harness maintain --map repository.json
```

## delivery

Purpose: Assess readiness and run authorized delivery stages.

Common commands:
```bash
karakana delivery readiness --help
karakana delivery run --help
```

Safe default behavior: Help is read-only. Execution can write state, publish or merge within granted authority.

Write/execute flags: Inspect the selected stage and its required approvals

Example:
```bash
karakana delivery --help
```

## dogfood

Purpose: Exercise Karakana on local projects.

Common commands:
```bash
karakana dogfood checklist
karakana dogfood list
```

Safe default behavior: A checklist creates local artifacts.

Write/execute flags: Inspect the chosen operation before running

Example:
```bash
karakana dogfood --help
```

## eval

Purpose: Run deterministic evaluations.

Common commands:
```bash
karakana eval list
karakana eval run
```

Safe default behavior: Runs produce local reports.

Write/execute flags: run

Example:
```bash
karakana eval list
```

## okf

Purpose: Check and navigate knowledge concepts.

Common commands:
```bash
karakana okf validate
karakana okf context --help
```

Safe default behavior: Validation reads local concepts.

Write/execute flags: Review proposal options separately

Example:
```bash
karakana okf validate
```

## plan

Purpose: Compose a planning prompt.

Common commands:
```bash
karakana plan --help
```

Safe default behavior: No model call.

Write/execute flags: See help for output options

Example:
```bash
karakana plan --help
```

## version

Purpose: Show package and runtime version metadata.

Common commands:
```bash
karakana version
```

Safe default behavior: Read-only.

Write/execute flags: None

Example:
```bash
karakana version
```

## doctor

Purpose: Run local health checks.

Common commands:
```bash
karakana doctor
```

Safe default behavior: Read-only plus local artifacts.

Write/execute flags: None

Example:
```bash
karakana doctor
```

## capacity

Purpose: Check local headroom before costly work.

Common commands:
```bash
karakana capacity check
karakana capacity check --json
```

Safe default behavior: Measures resources and removes a small write probe in each storage directory.

Write/execute flags: --temp-dir and minimum MiB options match the planned workload.

Example:
```bash
karakana capacity check
```

## config

Purpose: Inspect and validate configuration.

Common commands:
```bash
karakana config show
karakana config validate
karakana config paths
```

Safe default behavior: Read-only.

Write/execute flags: None

Example:
```bash
karakana config validate
```

## memory

Purpose: Inspect ubongo memory.

Common commands:
```bash
karakana memory validate --project karakana
```

Safe default behavior: Read-only validation.

Write/execute flags: None

Example:
```bash
karakana memory validate --project karakana
```

## handoff

Purpose: Create and load project session handoffs.

Common commands:
```bash
karakana handoff load --project msc-platform --skillpack msc-platform
karakana handoff refresh --project msc-platform --skillpack msc-platform
```

Safe default behavior: Append-only local artifacts; load recovers bounded state when absent.

Write/execute flags: --no-create, --no-write, --no-handoff

Example:
```bash
karakana handoff doctor --project msc-platform
```

## milestone

Purpose: Decide the next project milestone and generate instructions.

Common commands:
```bash
karakana milestone next --project msc-platform --skillpack msc-platform
```

Safe default behavior: Artifact-only; strict mode blocks unresolved planning risk.

Write/execute flags: --write-instructions

Example:
```bash
Review .karakana/milestones/<run-id>/next-milestone.md
```

## skill

Purpose: Inspect, validate, and index skills.

Common commands:
```bash
karakana skill validate-all
karakana skill index
```

Safe default behavior: Dry-run index by default.

Write/execute flags: --write for index writes

Example:
```bash
karakana skill validate-all
```

## skillpack

Purpose: Inspect and activate project skillpacks.

Common commands:
```bash
karakana skillpack list
karakana skillpack activate karakana
```

Safe default behavior: Activation writes local .karakana state only.

Write/execute flags: None

Example:
```bash
karakana skillpack validate-all
```

## workspace

Purpose: Coordinate read-only multi-project state.

Common commands:
```bash
karakana workspace status
karakana workspace handoff --project nhrdm
```

Safe default behavior: Read-only or artifact generation.

Write/execute flags: None

Example:
```bash
karakana workspace status
```

## campaign

Purpose: Check and supervise an approved backlog simulation.

Common commands:
```bash
karakana campaign plan <manifest.json>
karakana campaign preflight <id>
karakana campaign start <id>
karakana campaign status <id>
```

Safe default behavior: Local state and a transient user service with simulated workers.

Write/execute flags: approve <id> --digest <sha256>

Example:
```bash
karakana campaign start <id> --seconds 300
```

## model

Purpose: Inspect routing and controlled live model calls.

Common commands:
```bash
karakana model route --task-type planning
```

Safe default behavior: Dry-run unless --live is used.

Write/execute flags: --live

Example:
```bash
karakana model route --task-type planning
```

## github

Purpose: Watch CI, generate GitHub artifacts and make explicit writes.

Common commands:
```bash
karakana github issue-triage --help
karakana github watch-ci --help
```

Safe default behavior: watch-ci reads GitHub Actions through gh. Other commands generate artifacts by default.

Write/execute flags: Explicit create/comment flags

Example:
```bash
karakana github --help
```

## trace

Purpose: Inspect local traces.

Common commands:
```bash
karakana trace latest
```

Safe default behavior: Read-only.

Write/execute flags: None

Example:
```bash
karakana trace latest
```

## improve

Purpose: Generate reviewable improvement proposals.

Common commands:
```bash
karakana improve propose --help
```

Safe default behavior: Proposal only by default.

Write/execute flags: --write or publish flags where supported

Example:
```bash
karakana improve --help
```

## action

Purpose: Extract reviewable actions from model responses.

Common commands:
```bash
karakana action extract --from-response <path>
```

Safe default behavior: Artifact generation only.

Write/execute flags: Publish flags are explicit

Example:
```bash
karakana action list
```

## codex

Purpose: Generate Codex handoffs, capture diffs, review patches, or start Codex with visible Karakana context.

Common commands:
```bash
karakana codex start --project karakana --skillpack karakana -- --model gpt-5.6-sol
karakana codex handoff <action-run-id>
```

Safe default behavior: No Codex execution by default except explicit `codex start`; launcher prints and flushes handoff context before exec, injects session context as Codex's initial prompt for fresh interactive launches, and bootstraps a missing project .venv unless --no-bootstrap is used. If `karakana` is not on PATH and .venv is missing, use `python -m karakana codex start --project <project>` from the source checkout.

Write/execute flags: --execute, --print-only, --no-create, --no-pause, --inline, --no-bootstrap, --no-inject-prompt

Example:
```bash
karakana codex start --project karakana --skillpack karakana --print-only
```

## copilot

Purpose: Start GitHub Copilot CLI with visible Karakana handoff context.

Common commands:
```bash
karakana copilot start --project karakana --skillpack karakana -- --model gpt-5.4
```

Safe default behavior: Explicit launcher prints handoff context before exec; --print-only previews without launch.

Write/execute flags: --print-only, --no-create, --no-pause

Example:
```bash
karakana copilot start --project karakana --skillpack karakana --print-only
```

## patch

Purpose: Gate, branch, apply, and commit reviewed patches locally.

Common commands:
```bash
karakana patch gate --patch-run <id>
```

Safe default behavior: Dry-run by default.

Write/execute flags: --write, --create, --stage

Example:
```bash
karakana patch status --patch-run <id>
```

## ingest

Purpose: Distill selected evidence into reviewable candidates.

Common commands:
```bash
karakana ingest file README.md --classify
```

Safe default behavior: No writes by default.

Write/execute flags: --write

Example:
```bash
karakana ingest list
```

## requirements

Purpose: Generate PRDs, stories, issues, and readiness checks.

Common commands:
```bash
karakana requirements prd --from-note "..."
```

Safe default behavior: Artifact generation only.

Write/execute flags: --create-issues is explicit if supported

Example:
```bash
karakana requirements list
```

## crosslink

Purpose: Detect reusable cross-project patterns.

Common commands:
```bash
karakana crosslink scan --workspace nimr
```

Safe default behavior: Scan/propose only; apply is dry-run.

Write/execute flags: --write, --allow-high-risk

Example:
```bash
karakana crosslink list
```

## protocol

Purpose: Classify work, produce protocol artifacts, and gate reproducibility.

Common commands:
```bash
karakana protocol start --task "Plan a database schema migration" --project karakana
karakana protocol template requirements_note
karakana protocol missing --trace <run-id>
karakana protocol attach --trace <run-id> --kind requirements_note --path docs/requirements/example.md
karakana protocol check --trace <run-id>
```

Safe default behavior: Local artifact generation and trace updates only.

Write/execute flags: --write-plan writes protocol-start artifacts; --output writes templates; handoff and patch gates use --require-protocol-pass for enforcement.

Example:
```bash
karakana protocol validate-all
```

## release

Purpose: Run release checks and generate release artifacts.

Common commands:
```bash
karakana release check
karakana release notes
```

Safe default behavior: No publishing by default.

Write/execute flags: --full preflights capacity before running slower local checks

Example:
```bash
karakana release checklist
```

## docs

Purpose: Generate/check documentation and explicitly prepare, check or verify document tasks.

Common commands:
```bash
karakana docs command-reference
karakana docs check
karakana docs content check --request docs/skills/engineering-artifact-catalogue/content-checks/check-example.json
karakana docs content verify --request REQUEST.json --bundle .karakana/document-tasks/CHECK-RUN-ID
karakana docs content prepare --request docs/skills/engineering-artifact-catalogue/content-checks/prepare-example.json
```

Safe default behavior: Command reference previews by default; content prepare/check/verify create fresh local bundles, preserve separate completeness/freshness/acceptance states and run no model.

Write/execute flags: --write for command reference; content commands --output select a fresh directory under .karakana/; verify requires --bundle

Example:
```bash
karakana docs content prepare --request docs/skills/engineering-artifact-catalogue/content-checks/prepare-example.json --format json
```

## Registered commands

Use `--help` on any command for its current arguments.

```text
karakana action extract
karakana action latest
karakana action list
karakana action publish
karakana action show
karakana campaign approve
karakana campaign assign-reviewer
karakana campaign attention
karakana campaign cancel
karakana campaign complete
karakana campaign issue
karakana campaign notices
karakana campaign pause
karakana campaign plan
karakana campaign preflight
karakana campaign recovery
karakana campaign resolve-attention
karakana campaign resume
karakana campaign simulate
karakana campaign start
karakana campaign status
karakana capacity check
karakana codex capture-diff
karakana codex capture-tests
karakana codex execute
karakana codex handoff
karakana codex review-patch
karakana codex run
karakana codex start
karakana codex summarize-patch
karakana component init
karakana config paths
karakana config show
karakana config validate
karakana copilot start
karakana crosslink apply
karakana crosslink list
karakana crosslink propose
karakana crosslink review
karakana crosslink scan
karakana crosslink show
karakana delivery explain
karakana delivery integrate
karakana delivery pr
karakana delivery preview
karakana delivery proposal active
karakana delivery proposal create
karakana delivery proposal publish
karakana delivery proposal reject
karakana delivery proposal rollback
karakana delivery proposal show
karakana delivery readiness
karakana delivery recovery begin
karakana delivery recovery claim
karakana delivery recovery control
karakana delivery recovery finish
karakana delivery recovery history
karakana delivery recovery observe
karakana delivery recovery reconcile
karakana delivery recovery resume
karakana delivery recovery start
karakana delivery recovery wait
karakana delivery release
karakana delivery replay
karakana delivery review claim
karakana delivery review submit
karakana delivery run
karakana docs check
karakana docs command-reference
karakana docs content check
karakana docs content prepare
karakana docs content verify
karakana doctor
karakana dogfood analyze
karakana dogfood backlog
karakana dogfood checklist
karakana dogfood latest
karakana dogfood list
karakana dogfood report
karakana dogfood requirements
karakana dogfood run
karakana dogfood show
karakana eval latest
karakana eval list
karakana eval report
karakana eval run
karakana eval show
karakana github ci-failure
karakana github issue-triage
karakana github pr-review
karakana github watch-ci
karakana handoff create
karakana handoff doctor
karakana handoff list
karakana handoff load
karakana handoff outcome
karakana handoff refresh
karakana handoff show
karakana harness check
karakana harness diagnose
karakana harness doctor
karakana harness explain
karakana harness maintain
karakana harness quality
karakana harness trace
karakana improve apply
karakana improve latest
karakana improve list
karakana improve propose
karakana improve publish
karakana improve show
karakana ingest action
karakana ingest apply
karakana ingest file
karakana ingest list
karakana ingest note
karakana ingest patch-review
karakana ingest proposal
karakana ingest review
karakana ingest scan
karakana ingest show
karakana ingest trace
karakana memory list-projects
karakana memory show
karakana memory validate
karakana milestone next
karakana model check
karakana model complete
karakana model config
karakana model list
karakana model review
karakana model route
karakana okf context
karakana okf propose
karakana okf scan-promotions
karakana okf validate
karakana patch apply
karakana patch attach-test
karakana patch branch
karakana patch commit
karakana patch gate
karakana patch status
karakana patch summary
karakana plan
karakana project adopt
karakana project init
karakana protocol artifacts
karakana protocol attach
karakana protocol check
karakana protocol classify
karakana protocol list
karakana protocol missing
karakana protocol show
karakana protocol start
karakana protocol template
karakana protocol validate
karakana protocol validate-all
karakana release check
karakana release checklist
karakana release notes
karakana requirements issues
karakana requirements latest
karakana requirements list
karakana requirements prd
karakana requirements publish
karakana requirements ready
karakana requirements show
karakana requirements stories
karakana skill index
karakana skill list
karakana skill show
karakana skill validate
karakana skill validate-all
karakana skillpack activate
karakana skillpack current
karakana skillpack list
karakana skillpack show
karakana skillpack summary
karakana skillpack validate
karakana skillpack validate-all
karakana trace latest
karakana trace list
karakana trace show
karakana trace summary
karakana version
karakana workspace activate
karakana workspace current
karakana workspace handoff
karakana workspace list
karakana workspace plan
karakana workspace show
karakana workspace status
karakana workspace summary
karakana workspace validate
karakana workspace validate-all
```
