"""Generate Karakana CLI command reference."""

from __future__ import annotations


COMMAND_GROUPS = {
    "project": ("Prepare repository records.", "karakana project init parcel --example\nkarakana project adopt --help", "Preview proposed files.", "--write creates new files", "karakana project init parcel --example"),
    "component": ("Prepare an owned component contract.", "karakana component init shipping --owner Fulfilment", "Preview the contract and policy.", "--write creates new files", "karakana component init --help"),
    "harness": ("Inspect rules, enforce maps and diagnose delivery behavior.", "karakana harness explain\nkarakana harness check --map repository.json\nkarakana harness maintain\nkarakana harness quality --map repository.json\nkarakana harness doctor --static", "Map checks are static. Development checks run tests. Diagnosis creates local evidence.", "--map selects a repository, --changed selects development checks", "karakana harness maintain --map repository.json"),
    "delivery": ("Assess readiness and run authorized delivery stages.", "karakana delivery readiness --help\nkarakana delivery run --help", "Help is read-only. Execution can write state, publish or merge within granted authority.", "Inspect the selected stage and its required approvals", "karakana delivery --help"),
    "dogfood": ("Exercise Karakana on local projects.", "karakana dogfood checklist\nkarakana dogfood list", "A checklist creates local artifacts.", "Inspect the chosen operation before running", "karakana dogfood --help"),
    "eval": ("Run deterministic evaluations.", "karakana eval list\nkarakana eval run", "Runs produce local reports.", "run", "karakana eval list"),
    "okf": ("Check and navigate knowledge concepts.", "karakana okf validate\nkarakana okf context --help", "Validation reads local concepts.", "Review proposal options separately", "karakana okf validate"),
    "plan": ("Compose a planning prompt.", "karakana plan --help", "No model call.", "See help for output options", "karakana plan --help"),
    "version": ("Show package and runtime version metadata.", "karakana version", "Read-only.", "None", "karakana version"),
    "doctor": ("Run local health checks.", "karakana doctor", "Read-only plus local artifacts.", "None", "karakana doctor"),
    "capacity": ("Check local headroom before costly work.", "karakana capacity check\nkarakana capacity check --json", "Measures resources and removes a small write probe in each storage directory.", "--temp-dir and minimum MiB options match the planned workload.", "karakana capacity check"),
    "config": ("Inspect and validate configuration.", "karakana config show\nkarakana config validate\nkarakana config paths", "Read-only.", "None", "karakana config validate"),
    "memory": ("Inspect ubongo memory.", "karakana memory validate --project karakana", "Read-only validation.", "None", "karakana memory validate --project karakana"),
    "handoff": ("Create and load project session handoffs.", "karakana handoff load --project msc-platform --skillpack msc-platform\nkarakana handoff refresh --project msc-platform --skillpack msc-platform", "Append-only local artifacts; load recovers bounded state when absent.", "--no-create, --no-write, --no-handoff", "karakana handoff doctor --project msc-platform"),
    "milestone": ("Decide the next project milestone and generate instructions.", "karakana milestone next --project msc-platform --skillpack msc-platform", "Artifact-only; strict mode blocks unresolved planning risk.", "--write-instructions", "Review .karakana/milestones/<run-id>/next-milestone.md"),
    "skill": ("Inspect, validate, and index skills.", "karakana skill validate-all\nkarakana skill index", "Dry-run index by default.", "--write for index writes", "karakana skill validate-all"),
    "skillpack": ("Inspect and activate project skillpacks.", "karakana skillpack list\nkarakana skillpack activate karakana", "Activation writes local .karakana state only.", "None", "karakana skillpack validate-all"),
    "workspace": ("Coordinate read-only multi-project state.", "karakana workspace status\nkarakana workspace handoff --project nhrdm", "Read-only or artifact generation.", "None", "karakana workspace status"),
    "campaign": ("Check and supervise an approved backlog simulation.", "karakana campaign plan <manifest.json>\nkarakana campaign preflight <id>\nkarakana campaign start <id>\nkarakana campaign status <id>", "Local state and a transient user service with simulated workers.", "approve <id> --digest <sha256>", "karakana campaign start <id> --seconds 300"),
    "model": ("Inspect routing and controlled live model calls.", "karakana model route --task-type planning", "Dry-run unless --live is used.", "--live", "karakana model route --task-type planning"),
    "github": ("Watch CI, generate GitHub artifacts and make explicit writes.", "karakana github issue-triage --help\nkarakana github watch-ci --help", "watch-ci reads GitHub Actions through gh. Other commands generate artifacts by default.", "Explicit create/comment flags", "karakana github --help"),
    "trace": ("Inspect local traces.", "karakana trace latest", "Read-only.", "None", "karakana trace latest"),
    "improve": ("Generate reviewable improvement proposals.", "karakana improve propose --help", "Proposal only by default.", "--write or publish flags where supported", "karakana improve --help"),
    "action": ("Extract reviewable actions from model responses.", "karakana action extract --from-response <path>", "Artifact generation only.", "Publish flags are explicit", "karakana action list"),
    "codex": ("Generate Codex handoffs, capture diffs, review patches, or start Codex with visible Karakana context.", "karakana codex start --project karakana --skillpack karakana -- --model gpt-5.6-sol\nkarakana codex handoff <action-run-id>", "No Codex execution by default except explicit `codex start`; launcher prints and flushes handoff context before exec, injects session context as Codex's initial prompt for fresh interactive launches, and bootstraps a missing project .venv unless --no-bootstrap is used. If `karakana` is not on PATH and .venv is missing, use `python -m karakana codex start --project <project>` from the source checkout.", "--execute, --print-only, --no-create, --no-pause, --inline, --no-bootstrap, --no-inject-prompt", "karakana codex start --project karakana --skillpack karakana --print-only"),
    "copilot": ("Start GitHub Copilot CLI with visible Karakana handoff context.", "karakana copilot start --project karakana --skillpack karakana -- --model gpt-5.4", "Explicit launcher prints handoff context before exec; --print-only previews without launch.", "--print-only, --no-create, --no-pause", "karakana copilot start --project karakana --skillpack karakana --print-only"),
    "patch": ("Gate, branch, apply, and commit reviewed patches locally.", "karakana patch gate --patch-run <id>", "Dry-run by default.", "--write, --create, --stage", "karakana patch status --patch-run <id>"),
    "ingest": ("Distill selected evidence into reviewable candidates.", "karakana ingest file README.md --classify", "No writes by default.", "--write", "karakana ingest list"),
    "requirements": ("Generate PRDs, stories, issues, and readiness checks.", "karakana requirements prd --from-note \"...\"", "Artifact generation only.", "--create-issues is explicit if supported", "karakana requirements list"),
    "crosslink": ("Detect reusable cross-project patterns.", "karakana crosslink scan --workspace nimr", "Scan/propose only; apply is dry-run.", "--write, --allow-high-risk", "karakana crosslink list"),
    "protocol": ("Classify work, produce protocol artifacts, and gate reproducibility.", "karakana protocol start --task \"Plan a database schema migration\" --project karakana\nkarakana protocol template requirements_note\nkarakana protocol missing --trace <run-id>\nkarakana protocol attach --trace <run-id> --kind requirements_note --path docs/requirements/example.md\nkarakana protocol check --trace <run-id>", "Local artifact generation and trace updates only.", "--write-plan writes protocol-start artifacts; --output writes templates; handoff and patch gates use --require-protocol-pass for enforcement.", "karakana protocol validate-all"),
    "release": ("Run release checks and generate release artifacts.", "karakana release check\nkarakana release notes", "No publishing by default.", "--full preflights capacity before running slower local checks", "karakana release checklist"),
    "docs": ("Generate/check documentation and explicitly prepare, check or verify document tasks.", "karakana docs command-reference\nkarakana docs check\nkarakana docs content check --request docs/skills/engineering-artifact-catalogue/content-checks/check-example.json\nkarakana docs content verify --request REQUEST.json --bundle .karakana/document-tasks/CHECK-RUN-ID\nkarakana docs content prepare --request docs/skills/engineering-artifact-catalogue/content-checks/prepare-example.json", "Command reference previews by default; content prepare/check/verify create fresh local bundles, preserve separate completeness/freshness/acceptance states and run no model.", "--write for command reference; content commands --output select a fresh directory under .karakana/; verify requires --bundle", "karakana docs content prepare --request docs/skills/engineering-artifact-catalogue/content-checks/prepare-example.json --format json"),
}


def render_command_reference() -> str:
    lines = ["# Karakana Command Reference", ""]
    for group, (purpose, commands, safe_default, flags, example) in COMMAND_GROUPS.items():
        lines.extend(
            [
                f"## {group}",
                "",
                f"Purpose: {purpose}",
                "",
                "Common commands:",
                "```bash",
                commands,
                "```",
                "",
                f"Safe default behavior: {safe_default}",
                "",
                f"Write/execute flags: {flags}",
                "",
                "Example:",
                "```bash",
                example,
                "```",
                "",
            ]
        )
    lines.extend(["## Registered commands", "", "Use `--help` on any command for its current arguments.", "",
                  "```text", *command_paths(registered()), "```", ""])
    return "\n".join(lines)


def registered():
    from typer.main import get_command
    from karakana.cli import app

    return get_command(app).commands


def command_paths(commands, prefix="karakana"):
    for key, command in sorted(commands.items()):
        path = f"{prefix} {key}"
        children = getattr(command, "commands", {})
        if children:
            yield from command_paths(children, path)
        else:
            yield path


def reference_errors(path):
    commands = registered()
    differences = sorted(commands.keys() ^ COMMAND_GROUPS.keys())
    if differences:
        yield f"Command descriptions disagree with the registered CLI for {differences}."
    for group, (_, examples, _, _, example) in COMMAND_GROUPS.items():
        for line in [*examples.splitlines(), example]:
            if not line.startswith("karakana "):
                continue
            choices = commands
            for word in line.split()[1:]:
                if not choices or word.startswith("-"):
                    break
                if word not in choices:
                    yield f"Unknown command in {group} example {line}."
                    break
                choices = getattr(choices[word], "commands", {})
    if path.read_bytes() != render_command_reference().encode("utf-8"):
        yield "The rendered command reference is stale."
