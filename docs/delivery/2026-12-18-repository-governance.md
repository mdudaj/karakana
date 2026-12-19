# Repository maps, component boundaries and onboarding

An agent entering a new or established project needs to locate the authoritative requirement, allowed dependencies, working example and checks for a change without relying on the last conversation. At 1d89445 the eight engineering rules detect drift in selected records and enforce pure decisions. A disposable archive still passed all 268 engineering cases with a reverse import from the journal to the CLI and an unindexed spec containing a broken link. The rendered command reference matched its source yet omitted six registered command groups.

## Scope and decisions

On 18 December 2026 the owner accepted H10 through H14 before real onboarding, following the [repository guidance](https://openai.com/index/harness-engineering/) assessment and standalone templates. This is the named group in mdudaj/karakana targeting main under [the engineering process](../engineering-process.md). Use ordered task branches, one reviewed PR and pinned squash per milestone. Workstation tests use disposable layouts. GitHub runs the delivery PR checks. Reuse approval while scope is unchanged. No H15, production deployment, credentials, live model calls or modifications to other projects.

A project keeps its own vocabulary, authoritative records and layout. Adapt the evaluated Markdown and version 1 JSON templates. Use static Python inspection for the first executable language profile. Treat all project data as input, never as executable instructions. Formation of a draft, a static pass, behavioral evidence and an authorization decision are separate facts. Existing mandatory checks and independent review stay in force.

| Milestone and requirement | Design and acceptance |
| --- | --- |
| H10 · Project templates and adoption | Package new-project, adoption and component resources with Karakana. Preview by default. An explicit write creates new files without replacing existing files. Exercise clean installation, a runnable example and a second layout with preserved source hashes. |
| H11 · Component rules | Discover ownership, allowed dependency directions, public boundaries and checks from protected paths. Verify illegal imports, hidden dependencies, missing ownership and valid counterparts. Start with the delivery package including journal independence. Report locations, repair and rerun. |
| H12 · Repository knowledge | Verify indexed records and local references. Detect missing or stale generated documentation against the CLI surface. Provide compact navigation and versioned decisions, plans and evidence without duplicating native sources or private traces. |
| H13 · Quality and maintenance | Report per-component status, known debt, regressions, ownership, expiry and remedies. Prevent new violations from inheriting historical permission. Keep audits read-only and repeatable. |
| H14 · Qualification | Establish explicit onboarding readiness. Exercise a representative change, fault, repair and independent verification in fresh disposable projects. Require evidence for claims beyond static conformance. A fresh agent must be able to work from the repository alone. |

For each stage run focused positive and negative cases, the prior and current engineering checks, regression tests, evaluations, installed-package verification and independent review. Confirm the merged tree before advancing. Preserve an auditable handoff. Revert a failing integration through a reviewed change, retaining any project-authored records. Keep earlier commands available throughout.

## H10 · Prepare records

Use the installed CLI from a trusted workstation. All three commands preview the proposed files by default. Add `--json` for the file list, proposed maps and next step. Repeat with `--write` to create the selected files. The examples below use separate scratch directories.

```sh
karakana project init clinic --name Clinic --owner "Intake team" --component intake
karakana project init parcel --example --write
(cd parcel && python3 -IB tests/test_shipping.py)
karakana project adopt existing --name Clinic --owner "Intake team" --component intake --source-root lib --record guide.md --test tests/test_intake.py
karakana component init outbox --root existing --owner "Integration team"
```

- A new project receives a short entry guide, architecture map, indexed specifications, design records, plans, debt, operations and a draft component. Replace double-braced fields, adjust the sample paths and add real tests before enforcement. The optional parcel example has its own identity, data and local tests.
- Adoption inventories a bounded Python import root under an existing project. Repeat `--record` and `--test` with existing relative paths. Only the new `karakana-adoption/` directory receives files. Inspect the proposed entry-guide fragments and map each unclassified module to a reviewed layer. No existing import or test is automatically trusted. Keep existing CI in place.
- Component creation puts a contract and policy in `docs/components/ID/`. Review their ownership, public entry points, tests and allowed imports before adding the policy path to the project's components list. Each component owns its state and decisions. Shared services enter through explicit interfaces.

Use an empty destination for a new project and a single writer during generation. Linked paths and existing targets are refused. A write interrupted by filesystem failure can leave partial output. Inspect it against the preview before continuing. Retain any local edits. The CLI never executes a generated project or installs its dependencies.

## H11 · Enforce component boundaries

From a project root, use a trusted installation to inspect a repository-relative map. The parcel example and this checkout use `repository.json`. Adopted projects can use `karakana-adoption/repository.json` after completing the draft. Paths in both JSON files are relative to the project root except module paths and public entries, which start at `source_root`.

```sh
karakana harness explain src/shipping/service.py --map repository.json
karakana harness check --map repository.json --json
```

Each Python file in the source directory has one owner and one layer. In the [delivery policy](component.json), `allow` maps a caller to permitted layers within that component, including any permitted same-layer calls. `external` lists exact import modules per layer. A component in `uses` exposes only its listed public modules. Declare a dotted `package` on the project when the directory is itself a package. Keep tests and the governing record accessible. Complete the contract before requesting approval for a new edge.

In Karakana, entry points compose controllers and adapters. Existing controller and preview interactions remain explicit. The journal persists evidence without importing controllers or commands. Use `karakana harness explain karakana/campaigns/delivery/journal.py --map repository.json` for permitted imports and regression tests. The development check also reads the root map when present. CI explicitly requires it. Preserve the separate decision rules and the full behavioral suite.

Checks inspect explicit Python import statements, including function-local imports, without executing the target or its tests. They cannot resolve runtime loading, re-exports, names bound to attributes or side effects. The import root and dependencies outside it require review. A failure names the affected path and repair. Restore missing ownership, move the caller or inject a permitted interface, rerun the check, then run the component tests.

## H12 · Keep knowledge current

Install the content extra with `python -m pip install ".[content]"` from a trusted Karakana checkout for mapped checks. Development installations already include the parser. Use [the repository guide](../index.md) for the authoritative records and [the command reference](../command-reference.md) for the registered CLI. Run `karakana harness maintain --map repository.json` at the project root to get a read-only repair list. The mapped check and maintenance command share the same gate. The development commands also apply it to Karakana's checked-in map.

Index every Markdown file (`.md` and `.markdown`, case insensitive) under `document_root` once through the project records or a component contract. Include other required UTF-8 records explicitly. The gate checks record presence, unfinished template fields, conflicting component identities and owners in template metadata, Markdown links and images to local files, simple heading fragments and explicit lowercase anchor IDs. Code examples and remote URLs are outside link validation. Resolve conflicting facts with the owner before changing the policy. Review prose and source authority independently.

Karakana declares its generated path in `karakana_reference`. Add or update top-level descriptions in `karakana/docs/command_reference.py`, run `python -m karakana docs command-reference --write` in the trusted checkout, then rerun maintenance. Even a freshly rendered file fails if its description inventory differs from the CLI. The renderer lists registered command paths recursively. Review argument examples against help when behavior changes.

The Python profile treats `from json import tool` as a dependency on `json` because the imported name could be an attribute. An explicit `import json.tool` requires that exact external entry. Local submodules present in the map take precedence over the attribute interpretation.

## H13 · Measure regressions and retire debt

Run `karakana harness quality --map repository.json --json` from the root. Each component lists its owner, modules, tests, blocking findings and known debt. Shared problems block every affected component. The report always marks behavior unverified. Use independent behavioral evidence to complete the [delivery plan](../engineering-process.md).

For an existing project, review the original findings against the accepted revision. Use a separate version 1 register such as [Karakana's zero-debt baseline](quality.json). Set `policy` to the quality report's digest of the project map and component definitions. Each entry in `debt` requires the reported EDGE `fingerprint`, `owner`, `reason`, `remedy` and `expires` as YYYY-MM-DD. The expiry date is the first UTC day the entry blocks. Keep the register under independent review. An independently controlled copy of the reviewed register is required when evaluating an untrusted change.

```sh
karakana harness quality --baseline docs/delivery/quality.json
```

A match covers one exact file digest, path, import, line and owning layer. Any edit to that file forces reassessment. Only clean and exact known-debt reports exit successfully. Expired, duplicated, unmatched or malformed entries, changed scope or policy, new violations and broken records fail. After a repair, verify the behavior and remove the obsolete entry in the same reviewed change. Never regenerate the baseline automatically. The strict check, maintenance command and existing CI gates continue to report every violation. Karakana CI runs both the strict gate and the reviewed register comparison on each PR.

## H14 · Qualify onboarding without conversation history

Use a stable checkout and a trusted Karakana installation with the content extra. Start with the entry guide. A project with its own layout can pass indexed paths using `--guide` and `--architecture`. For an adopted pilot, add `--map karakana-adoption/repository.json` on both calls.

```sh
karakana harness doctor --static --json
karakana harness doctor --evidence evidence.json --json
```

1. Static discovery requires the strict map, ownership, entry guide, architecture record and checks. It returns `static-only`, a candidate digest and an `evidence_template` object. Save the nested object as a private report in the project root. The digest covers the selected guide and architecture paths and the exact bytes and names of the map, component policies, records, mapped Python files and declared tests. Include any other critical inputs in the reviewed scope and use the full repository revision for delivery.
2. Let a fresh agent work from the project records alone in a disposable checkout. The trusted host runs the relevant tests and independently exercises the change, denial without unintended effects and recovery. Confirm the candidate again after tests. If inputs change, collect fresh observations.
3. The host authenticates the author and a distinct independent reviewer and records their identities in `author` and `reviewer`. Keep the complete `tests` list. For each outcome in `outcomes`, supply `status` of `passed` only after verification, a repository-relative `artifact` file and its lowercase SHA-256 in `sha256`. The review must have separate content from test output. Keep artifacts outside mapped inputs and out of Git.
4. The evidence check verifies the recorded file digests and report structure. Missing, changed or failed evidence holds. A plain doctor invocation also holds without a report. Only explicit static discovery can succeed without one. A result of `evidence-complete` does not authenticate the observer, interpret arbitrary logs, execute project code or authorize delivery. Reject untrusted reports. Preserve independent review, CI and mode-specific checks.

### Disposable qualification on 18 December 2026

[The fixture](../../tests/onboarding_fixture.py) prepares a new parcel project and an existing reservation project with its own layout. A fresh agent received only the directories, CLI location and instructions to follow their entry guides. Both seeded dependencies failed before repair. The agent removed the unused helpers, changed validation, extended tests, updated records and requested review. Both project maps and import policies remained byte-identical. The lead independently inspected the diffs and ran the project tests and separate public API probes.

| Project and candidate | Requested capability | Observation |
| --- | --- | --- |
| Parcel · `5a946d84f8e9e2b2d5a038fe6df540d51b919c5ca3239602330c06c2d8fae963` | Accept 1–12 ASCII alphanumeric characters. Keep the service independent of storage. | 4 tests, 6 accepted, 12 denied without mutation and 6 retries with one effect. |
| Desk · `fe693ccca43bcb1962eaf39615fdd05355fa67f603c2cdb4b40f15d19ed5d51f` | Accept 2–6 ASCII digits, preserve leading zeros and remove the undeclared OS import. | 3 tests, 7 accepted, 12 denied without mutation and 7 retries with one effect. |

Both reports reached `evidence-complete`. These exercises qualify two local Python layouts. The [regression suite](../../tests/test_repository_qualification.py) repeats fixture recovery and report invalidation checks. Real project selection, its verification adapter, production access and deployment remain outside this group.

### Django adoption

EDCS uses numbered Python migration files. The map accepts a filename such as `0001_initial.py` directly in a `migrations` package. Declare each file, its layer and permitted dependencies like any other source. Inspection parses the file without running migrations or accessing a database. Verify actual schema changes separately through the project's established process.
