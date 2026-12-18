# Karakana

Prepare [new projects, existing repositories and component contracts](docs/delivery/2026-12-18-repository-governance.md).

Karakana is a GitHub-native AI agent harness for managing multiple software, research, and infrastructure projects.

The goal is to provide a disciplined technical workshop where durable memory, reusable skills, model routing, GitHub workflows, evaluations, and human review work together.

```text
Karakana thinks and remembers.
Codex codes and tests.
GitHub governs.
Humans approve.
```

See the [architecture map](ARCHITECTURE.md) for module boundaries and engineering checks.

## Current Scope

The current implementation covers the local Karakana harness through evaluation and governance cleanup:

- Python package and CLI named `karakana`
- durable markdown memory under `ubongo/`
- project memory loading, validation, listing, and summary display
- reusable markdown skills under `skills/`
- prompt generation for planning, GitHub tasks, and Codex task prompts
- local traces under `.karakana/runs/`
- self-improvement proposal artifacts under `.karakana/proposals/`
- deterministic eval reports under `.karakana/eval-runs/`
- model provider abstraction with dry-run defaults
- cost-effective model routing and escalation guidance
- GitHub workflow scaffolding and explicit opt-in GitHub writes

## CLI

```bash
karakana --help
karakana version
karakana harness explain --changed --base main
karakana harness check
karakana harness maintain
karakana harness diagnose
karakana delivery preview
karakana delivery preview --capability offline-handoff
karakana delivery preview --serve
karakana delivery preview --serve --team-summary
karakana delivery pr --help
karakana delivery integrate --help
karakana delivery release --help
karakana delivery review --help
karakana delivery proposal --help
karakana delivery proposal active --project roster
karakana memory list-projects
karakana memory validate --project karakana
karakana memory show --project karakana
karakana skill list
karakana skill show invenio-framework
karakana skill validate skills/invenio-framework
karakana skill validate-all
karakana plan --project karakana --skill karakana-self-improvement --task "Design the next improvement loop"
karakana codex run --project karakana --skill karakana-self-improvement --task "Implement reflection trace schema"
karakana eval run
karakana model route --task-type planning
karakana model route --task-type routine_code_implementation
karakana skillpack list
karakana skillpack validate-all
karakana handoff load --project msc-platform --skillpack msc-platform
karakana milestone next --project msc-platform --skillpack msc-platform --write-instructions
karakana workspace list
karakana workspace status
karakana crosslink scan --workspace nimr
```

## Model Routing

Karakana uses the cheapest capable model first:

- GPT-6 Luna: focused research, summaries, routine code, tests and task drafting.
- GPT-6 Sol: control-plane judgment, planning, architecture, implementation and review; medium reasoning normally, high for consequential risk.
- GPT-6 Astra: explicit exceptional-task selection, not an automatic default.
- GPT-5.6 Luna/Sol: explicit availability fallbacks; legacy manual overrides remain supported.

See [routing policy](docs/gpt-6-routing.md) and [reuse-aware handoffs](docs/cost-aware-continuation.md).
Recommendations do not switch an active session or prove account availability.

Inspect routing decisions with:

```bash
karakana model route --task-type payment_or_billing_logic
```

## Skills and Tools

Skills live under `skills/<name>/SKILL.md` and describe repeatable workflows, risks, checks, and output expectations.
Tools live under `karakana/tools/` and execute tightly scoped deterministic operations.

Use `viewflow-framework` for Django Viewflow workflow, frontend, process-state, task-transition, approval, assignment, and workflow-permission tasks.
Combine it with `django-debugging` for general Django errors, `gepg-billing` when billing workflows use Viewflow, and `invenio-framework` when repository or project workflows use Viewflow.

See:

- `docs/skills.md`
- `docs/skillpacks.md`
- `docs/workspaces.md`
- [Backlog campaign simulator](docs/backlog-campaigns.md)
- [Read-only delivery readiness and Adaptive scheduling](docs/delivery-readiness.md)
- [Local recovery and review reuse](docs/delivery/2026-12-17-m2-recovery.md)
- [Verify a local capability and recover a document handoff](docs/delivery/2026-12-17-h6-capability-preview.md#operator-guide)
- [Resume an interrupted local Preview](docs/delivery/2026-12-17-h7-preview-recovery.md#operator-guide)
- [Recover interrupted PR creation, independent review and integration](docs/delivery/2026-12-17-h8-integration-recovery.md#operator-guide)
- [Run an approved delivery across mode gates](docs/delivery/2026-12-17-h9-delivery-orchestration.md#operator-guide)
- [Run a disposable roster Preview](docs/delivery/2026-12-17-m3-preview.md)
- [Integrate approved PRs in order](docs/delivery/2026-12-17-m5-integration.md#operator-guide)
- [Diagnose, reproduce and recheck a roster failure](docs/delivery/2026-12-17-h4-runtime-visibility.md#operator-guide)
- [Verify a roster upgrade and restore](docs/delivery/2026-12-17-h3-behavior.md#operator-guide)
- [Qualify a disposable release and rehearse recovery](docs/delivery/2026-12-17-m6-release.md#operator-guide)
- [Delegate independent review and handle blockers](docs/delivery/2026-12-17-independent-review.md#host-procedure)
- [Publish and monitor a verified pull request](docs/delivery/2026-12-17-m4-pull-request.md#operator-guide)
- `docs/skill-vs-tool-policy.md`

## Repository Layout

```text
karakana/
├── karakana/          # Python package
├── skills/            # reusable skill instructions
├── evals/             # built-in evaluation cases
├── ubongo/            # durable project and global memory
├── workspaces/        # multi-project workspace definitions
├── docs/              # governance and contributor guidance
├── AGENTS.md          # coding-agent instructions
├── KARAKANA.md        # project contract
└── KARAKANA_AGENT_GUIDE.md
```

## Safety Principles

- Important changes should be traceable through GitHub.
- Memory and skill changes should be proposed through pull requests.
- Risky actions require explicit human approval.
- The harness must not silently mutate production systems, secrets, or protected branches.
- The MVP should prefer markdown, YAML, and JSON over databases.

## Development Status

Live model calls, Codex execution, GitHub writes, and proposal application remain explicit opt-in paths. The default workflow is local, deterministic, artifact-based, and reviewable.

## Workspaces

Workspaces group projects while keeping their memory, skillpacks, paths, and status separate.

```bash
karakana workspace list
karakana workspace validate nimr
karakana workspace activate nimr
karakana workspace status --project nhrdm
karakana workspace handoff --project nhrdm
```

Workspace commands are read-only by default and do not run arbitrary project commands, execute Codex, apply patches, push, create PRs, deploy, or mix project memory.

The `nimr` workspace includes `msc-platform` at `../stemgen-platform`, the MSc research implementation and evaluation platform. This repository was previously named `msc-dissertation`; Karakana treats it as software for prototype workflow, evaluation support, and evidence generation rather than as a dissertation manuscript repository.

## Next Milestone Decisions

Before returning to an external assistant to ask "what next?", generate a local evidence-based decision:

```bash
karakana milestone next \
  --project msc-platform \
  --skillpack msc-platform \
  --workspace nimr \
  --write-instructions
```

The command inspects local project context and recent artifacts, writes a multi-criteria candidate decision under `.karakana/milestones/`, refreshes the project handoff unless opted out, and never executes, pushes, or deploys the generated instruction.

## Session Handoffs

This repository includes a project-local Codex `SessionStart` hook in `.codex/hooks.json`. In a trusted Codex project, the hook runs `.codex/hooks/karakana_session_start.sh` on startup or resume, loads the Karakana handoff, and writes the rendered session context to `.karakana/session-start.md`. Treat the hook as a durable local artifact writer; Codex hook stdout can appear after the first prompt in local UI builds.

Codex requires review and trust for non-managed project hooks. If a new session warns that hooks need review, open `/hooks`, inspect the Karakana handoff hook, and trust it before relying on automatic loading.

Start every task by loading the latest project handoff. If none exists, Karakana recovers a lightweight handoff from bounded recent artifacts:

```bash
karakana handoff load --project <project> --skillpack <skillpack>
```

Load now starts with a quick reference: current backlog position, separately
recorded Implemented/Verified/Merged/Deployed/Accepted states, a sourced backlog
snapshot and the complete next-task brief. Missing states stay **Not recorded**;
the harness does not infer completion or approval. `handoff load --details` adds
advisory references and full continuation guidance. Changed or missing backlog
sources are reported for reconciliation without rewriting the saved snapshot.

Author an explicit snapshot when refreshing (all values are recorded claims):

```bash
karakana handoff refresh --project PROJECT --skillpack PROJECT \
  --backlog-position "R1 / UX stabilisation" \
  --delivery-state "implemented=local source complete" \
  --delivery-state "verified=focused and browser checks passed" \
  --delivery-state "merged=review pending" \
  --delivery-state "deployed=no deployment performed" \
  --delivery-state "accepted=named target acceptance open" \
  --backlog-source docs/backlog.md \
  --backlog-item 'UX-01|next|Qualify remaining form layout' \
  --backlog-item 'CI|deferred|Wait for owner-selected connectivity proof' \
  --next-task "Qualify remaining form layout" \
  --next-task-brief "Problem, preferred scope, acceptance and first action."
```

The source must exist and items require a source. Delivery stages and backlog
states are validated; use `--help` for values. Prefer the current authoritative
project backlog over old bootstrap memory. See the
[research, design and compatibility record](docs/delivery/2026-10-29-handoff-quick-reference.md).

To start an interactive agent while making the handoff visible before the agent UI takes over, use the Karakana launchers:

```bash
karakana codex start --project <project> --skillpack <skillpack> -- [codex args...]
karakana copilot start --project <project> --skillpack <skillpack> -- [copilot args...]
```

The launchers write `.karakana/session-start.md`, print and flush the session-start context, and then start the target CLI. For fresh interactive Codex launches, `karakana codex start` also writes `.karakana/codex-initial-prompt.md` and passes that context as Codex's initial prompt, so the model receives the handoff before the first user task instead of relying on delayed hook stdout. It skips prompt injection for Codex subcommands such as `resume`, for existing user prompts, and when `--no-inject-prompt` is used. `karakana codex start` bootstraps a missing project `.venv` by running `python -m venv .venv` and `.venv/bin/python -m pip install -e ".[dev]"` before launching Codex when a Karakana entrypoint is already available. If `karakana` is not on `PATH` and `.venv` is missing, run `python -m karakana codex start --project <project>` from the source checkout to bootstrap and re-enter through the new venv. Use `--no-bootstrap` to skip setup. `--print-only` previews without creating the environment or launching Codex. `karakana codex start --inline` passes `--no-alt-screen` to Codex so the printed context remains in terminal scrollback. Without `--inline`, both launchers pause before starting the target CLI unless `--no-pause` is used.

Read mandatory repository instructions and the listed inspect-first files. Do not reread files marked advisory unless the current task needs them.

End every task with an append-only refresh:

```bash
karakana handoff refresh --project <project> --skillpack <skillpack> --purpose "End of task handoff"
karakana handoff doctor --project <project>
```

Planning commands autoload the matching handoff unless `--no-handoff` is used. `milestone next` appends a handoff unless `--no-handoff-refresh` is used. Other project commands record a refresh reminder in their trace.

## Cross-Project Knowledge Links

Crosslinks scan workspace metadata, skillpacks, and safe artifact summaries to find reusable patterns without copying project memory:

```bash
karakana crosslink scan --workspace nimr
karakana crosslink scan --workspace nimr --projects billing,lims
karakana crosslink review <crosslink-id>
karakana crosslink propose <crosslink-id>
karakana crosslink apply <crosslink-id>
```

Crosslink apply is dry-run by default. Explicit writes are limited to shared knowledge paths and must not write to `ubongo/projects/*/`, mutate source code, execute Codex, push, create PRs, or deploy.
