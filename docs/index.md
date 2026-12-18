# Karakana repository guide

Start with the [architecture](../ARCHITECTURE.md) and [working agreement](../AGENTS.md). Follow the named source for each decision. Keep execution traces local.

| Question | Source of record | Verification |
| --- | --- | --- |
| What is in scope and who accepted it? | [Delivery plans](delivery/2026-12-18-repository-governance.md) and [engineering process](engineering-process.md) | Match acceptance evidence to the reviewed revision and merged tree. |
| Which decisions govern a change? | [Artifact policy](adr/0005-markdown-engineering-artifact-contract.md) and [research readiness](adr/0006-research-resolution-readiness.md) | Follow links in the relevant plan to decisions and tests. |
| What may delivery code import? | [Component policy](delivery/component.json) and [repository map](../repository.json) | Run `karakana harness check --map repository.json`. |
| Which commands exist? | [Generated command reference](command-reference.md) | Compare against the installed CLI with `karakana harness maintain --map repository.json`. |
| How do I verify and recover? | [Release](release.md), [safety](safety.md) and [troubleshooting](troubleshooting.md) | Exercise success, denial and recovery before integration. |

Update the relevant record and the map in the same reviewed change. Use the existing dated delivery record for the plan, decisions, evidence and remaining work.
