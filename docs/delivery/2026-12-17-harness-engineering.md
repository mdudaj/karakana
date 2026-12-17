# Making Karakana engineering rules discoverable and enforceable

Karakana helps operators obtain a working capability without supervising routine engineering. A developer or agent editing delivery code needs to find its boundaries, see a correct example, run the relevant checks and repair a failure before requesting review. A readiness calculation must depend only on supplied facts. A release, in contrast, must check live authority and observe real service responses.

## Decision and sequence

On 17 December the owner accepted prioritizing H1 and H2 in Karakana ahead of the separate version upgrade. The [approved group process](../engineering-process.md) applies to two ordered task branches in mdudaj/karakana targeting main. Publish feat/h1-engineering-map and then feat/h2-engineering-checks through separate PRs, independent technical review, current checks and pinned squash merges. Workstation tasks include local Git inspection, fixture experiments, implementation, tests and delegated review. GitHub runs PR checks. No deployment, permission change, secret, learning promotion, other repository or upgrade is included.

At 9e45030 a local experiment replaced the readiness report's supplied clock with an eager default reading the system clock. The fixture returned byte-identical output. All 1,555 tests and 193 evaluations passed. A guarded replay rejected that change. In a separate clone removing the status comparisons on the two CSV downloads failed both existing negative tests. Preserve the release tests and close the missing clock check.

The design combines [OpenAI's repository guidance and structural checks](https://openai.com/index/harness-engineering/), [Krenzel's isolated fast feedback](https://bits.logic.inc/p/ai-is-forcing-us-to-write-good-code), [Huntley's focused repair loop](https://ghuntley.com/loop/), [matklad's map of boundaries](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) and [Böckeler's pairing of guidance with feedback](https://martinfowler.com/articles/harness-engineering.html). Use the existing Typer conventions and [CLI guidelines](https://clig.dev/) for concise human output, stable JSON, clear scope, failure location and a repair action. No web surface, storage migration or service.

## Requirements, implementation and acceptance

| Slice | Design choice | Required evidence |
| --- | --- | --- |
| H1 navigation | Add a short root architecture map. Link it from task entry, README and project memory. Clarify the delivery package description. Use one typed index with stable IDs, owner, rationale, paths, examples, repair and test selectors. | A fresh reader can navigate from readiness to its clock rule and from the release monitor to legitimate time use. Check indexed files and test names against source. |
| H1 discovery | Add read-only `karakana harness explain` for a repository path or Git changes. Handle working, staged, untracked, deleted and renamed files. Shared or unknown scope selects the full pilot. | Tests cover selectors, path ambiguity, invalid inputs, clean checkout, missing base and JSON. Discovery reports guidance only. Never run commands supplied by a rule or by Git file names. |
| H2 enforcement | Add `karakana harness check` using the same selection. Restrict decision dependencies, guard replay, reuse release counterexamples and run the pilot in CI even on test-only changes. Keep candidate changes to checks subject to independent review. | Clean baseline passes. Seed clock reads including aliases, illegal dependencies and missing checks. Verify withdrawal, HTTP failures, valid monitor clock and actionable diagnostics. A failing, missing or stale required check cannot supply current evidence. |

Review the existing delivery contract, selection, readiness, runner and release stage alongside tests/test_delivery.py and tests/test_delivery_release.py. Use precise dependency rules because manifest.py contains both formatting helpers and operational code. Do not impose a ban on clocks across controllers. Start with deterministic rules. Keep architecture preferences advisory and avoid a repository-wide coverage mandate. Never grant authority through a rule, a check or an artifact.

For both slices run focused tests and counterexamples, then the full suite, deterministic evaluations, skill and skillpack checks, memory and OKF validation, independent review and hosted checks. Verify the merged tree and replay affected checks. Repair within scope, re-review changed revisions, and reserve escalation for real decisions. Roll back with reviewed reverts in reverse order, retaining the original delivery tests and approval model.

## H1 operator guide

Run from the repository root in the development environment. If the CLI is not installed, use `python -m karakana`. The pilot lists tests for independent verification. It gives no permission to act.

```bash
karakana harness explain
karakana harness explain karakana/campaigns/delivery/readiness.py
karakana harness explain --changed --base main --json
```

The default lists all pilot rules. A path selects matching rules. Git comparison includes changes since the merge base plus staged, unstaged and untracked paths. No changes lists all rules. A shared or unfamiliar path, missing Git history or an unusable base expands the result to all rules. Run the displayed tests alongside the regression suite. The existing matrix tests check decisions. H2 adds a specific guard for host dependencies.
