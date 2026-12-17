# H5 · Detect drift in Karakana's engineering guidance

Karakana helps developers and agents deliver a working feature without waiting for an operator at every step. The harness tells them which rules apply and runs those checks. A stale guide can send the agent to the wrong command. A deleted test selector or lowered minimum can quietly make a passing check less meaningful. Maintainers need a precise repair proposal before they can review a change.

## Decision and authority

On 17 December the owner approved H5 continuous maintenance and drift detection after H4. This is a bounded architecture and Python change under the [approved group process](../engineering-process.md) in mdudaj/karakana. Publish feat/h5-maintenance, open one PR to main, request independent review and squash the reviewed revision after passing checks. Local design, fixture trials, implementation, review and verification run on the workstation. GitHub runs the existing PR checks. Preserve human authority over policy and releases. No automatic edits, scheduler, deployment, external scanning or new permissions.

At 4e2349f the [architecture map](../../ARCHITECTURE.md) connects guidance and executable checks. The [engineering pilot](2026-12-17-harness-engineering.md) checks counts from the current index and runs the base checks against the candidate application. Those runs answer whether the application passes each set of tests. Neither compares the two sets of expectations. The navigation test checks the architecture filename as text, so a broken link can pass.

**Decision.** Use a separate, readable inventory of protected paths, selectors and minimum cases for the five pilot rules. Compare it with the active index and selection behavior. Keep guidance prose in the index. Protect the inventory by independent review and mutation tests. This adds a small review cost for changes to enforcement. Regenerating expectations during a scan would erase the evidence of loss. Reading a Git parent at runtime would exclude source archives and make results depend on branch history. Use the existing Markdown parser, registered CLI, Python syntax tree and decision boundary checks. Never execute a documented example, import test modules for inspection or follow a link outside the checkout.

## Acceptance and verification

| Need | Implementation and proof |
| --- | --- |
| Discoverable guidance | Check the three entry links, architecture guide links and headings, and documented harness commands in the map, README and linked operator guides. Break a real link, heading and option in separate copies. |
| Architecture | Inspect the existing decision boundary and mapped source references. Seed a forbidden dependency. Report its location and a specific repair. |
| Enforcement | Detect missing rules, lost path selection, missing test functions, duplicate selectors, missing guidance and weakened case counts. Mutate each independently. Keep the behavioral test suite. |
| Review | Give an ordered, concise text report and stable JSON with the affected files, findings, corrective actions and verification commands. Compare repeated output and prove the scan writes no proposals or patches. |
| Continuous operation | Check the live checkout from the existing full pytest job on every PR. Prove drift fails the same gate, restore the fixture and prove recovery. Check installed-package use, engineering checks, evals, pytest and independent review. |

## Operator guide

Run in a trusted, complete Karakana development checkout with development dependencies installed.

```bash
karakana harness maintain
karakana harness maintain --json
```

A clean scan exits 0. Drift exits 1. Inspect the proposal, repair only the affected files, repeat the scan and run `karakana harness check` and the full test suite. Submit the change for independent review. Keep the original expectations when fixing an accidental regression. For an intentional change, explain which guarantee replaces the old one and review the inventory and tests together. Never refresh the inventory just to clear a finding.

The PR test runs the same scan. The established engineering checks use a reduced source archive with a different purpose. Keep those checks intact. For rollback, revert the H5 change through review and retain the existing engineering and navigation tests. There is no persistent state to migrate.

## Scope and limits

The scan checks links to the map from README, AGENTS and the Karakana project architecture note. It checks relative links in the map and four engineering guides, including simple heading anchors in those guides. It parses direct and Python module harness examples in inline code and fenced blocks in the README, map and guides against the local command interface. Examples can use placeholders for run IDs. External links, prose accuracy and commands in other documents remain review work.

The five rule inventories live in karakana/harness/maintenance/expectations.py. The scan checks mappings, guidance fields, test function presence, obvious empty bodies and minimum counts. Default, shared and unknown path selections must retain all five rules. The maintenance test itself must assert on the scan result. The scan also checks imports and host access in the three decision modules. These structural checks cannot establish the quality of a test or detect every coordinated change to both a rule and its inventory. Use behavioral checks, deliberate defects and independent review. A clean scan reports how many cases are protected. Only the engineering check runs those cases.

A finding identifies a file, an optional line, the lost guarantee and a repair. JSON groups affected files and verification commands in a proposal for independent review. No scan applies a proposal. Exit 2 indicates a usage or environment problem. If the installed harness differs, run `python -m karakana harness maintain` from the checkout root. To exercise just the PR gate, run `python -m pytest -q tests/test_harness_maintenance.py::test_repository_maintenance`.
