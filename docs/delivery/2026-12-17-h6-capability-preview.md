# H6 · Run and verify a reviewed local capability

Karakana helps developers deliver working software without waiting for an operator at each step. A sender needs to transfer a static folder and a recipient needs to detect missing, changed or unexpected files. The roster developer needs the existing isolated import checks to keep working. Both need a single Preview command that runs the real product, handles a known interruption and checks the outcome independently.

## Decision and authority

The owner approved H6 on 17 December after the local transfer assessment at 8d2e9ef. Apply the [approved group process](../engineering-process.md) to feat/h6-capability-preview in mdudaj/karakana targeting main. Publish one PR, obtain independent review, pass current checks and squash the reviewed revision. Development, temporary trials and delegated review run on the workstation. GitHub runs the existing PR checks. No deployment, generic command execution, new credentials, live data, learning promotion or change to release authority.

The offline experiment at local candidate 47dff24 completed three runs with a separate driver. A deliberate omission of extra files escaped the 103 engineering cases and their fingerprint. The frozen observer caught it. The existing [roster Preview](2026-12-17-m3-preview.md) already pairs isolated trials with a [recovery journal](2026-12-17-m2-recovery.md). Reuse that controller and the reviewed CLI from the transfer experiment. Put the product and independent observer in the Python package so installed runs and the engineering fingerprint include both. Use a closed Python registry of reviewed definitions with fixed entry points, guidance, obligations and recovery limits. A command string in a document or a caller-supplied script must never grant execution authority.

## Acceptance and verification

| Need | Implementation and proof |
| --- | --- |
| A single operator flow | Extend delivery preview with a capability option. Keep the default roster, adaptive strategy, existing roster learning and interactive modes. Support sequential and parallel runs. Reject unknown capabilities and incompatible options before creating a journal. Give a short outcome and run ID in text, with structured evidence in JSON. |
| Complete proof | Bind named product files, the reviewed observer and definition to the journal. Require the exact typed observations from both isolated trials. Reject missing, conflicting or stale evidence. Test source changes, revocation and incomplete trials. Keep independent review mandatory for changes to the registry or tests. |
| Offline handoff | Use generated data only. Check GNU SHA-256 interoperability, denial, extra, missing and changed files, and separate recipient verification. Simulate losing the acknowledgement after one write. Reconcile the existing manifest independently. Repair only the one expected damaged fixture from a verified source. Hold unknown damage or unverified recovery input. Reverify all files before completion. |
| Roster | Keep existing independent HTTP and database checks, restart, idempotent retry, denial and one audit entry. Verify default and explicit roster and existing consumers. Local-only work must not require cloud capacity. Preserve attendance safeguards for arbitrary local tasks. |
| Continuous enforcement | Add a protected engineering rule, counterexamples and maintenance inventory. Prove the previously missed mutation changes the fingerprint and blocks both Preview and engineering checks. Exercise both commands from an installed wheel without the trial driver. Run existing and candidate checks, full pytest, evaluations and independent review. |

Inspect the preview controller, recovery and readiness logic, draft consumers, rule index and maintenance inventory together. Verify results against the [architecture map](../../ARCHITECTURE.md) and [maintenance procedure](2026-12-17-h5-maintenance.md). The design is ready for the bounded local implementation. To roll back, revert through a reviewed PR including the protected rule change. Preserve historical journal data and rerun Preview before relying on a different build.

## Operator guide

Run in a trusted development checkout or with the matching installation. The offline capability requires Linux with GNU sha256sum and a local filesystem supporting hard links. Both commands use temporary data and keep the local run history in the working directory.

```bash
karakana delivery preview --capability roster --json
karakana delivery preview --capability offline-handoff --json
```

A successful Preview attests only to the tested local capability. Inspect the run with `karakana delivery recovery resume RUN_ID`. Use a fresh Preview for changed code or observations. The existing interactive server and learning draft are roster-only. No release, arbitrary folder repair or external effect is authorized.

Each Preview runs a full and a targeted context trial in separate temporary directories. Use `--strategy sequential` to serialize them. The default adaptive strategy can run both at once. An interrupted roster import is checked against stored records before its idempotent retry. In the offline trial the sender exits after creating its manifest. The observer independently checks the existing manifest against GNU sha256sum before copying the folder. It detects an unlisted file, an omission and damaged content. Only the known damaged file can be restored once in each trial, after checking the original sender, manifest, recipient and current authority.

The result includes separate digests for the named candidate files and verifier, the journal binding and both observations. The journal uses the product digest as the Preview target head and the verifier digest as its base. These are local input identities. Changing either holds the previous result. The observer checks the executing Python code against the current source to catch stale imports and bytecode. If they differ, restart on a clean build with a fresh Python cache. Historical roster learning drafts from before this change need a new Preview. Generic recovery commands can inspect or stop a managed run. Only the Preview controller can supply its receipts. If the entire controller is interrupted, inspect the historical run and use a fresh Preview in a clean work directory. The interruption exercise covers a worker losing acknowledgement, not automatic restart of the controller.

The offline program itself is available with `python -m karakana.campaigns.delivery.preview.seal --help`. Use create or verify with a quiet, trusted folder and a separate trusted manifest outside the folder. File names must be printable UTF-8 without backslashes. The root name of a single dash is reserved for GNU standard input. Verification covers file names and contents, excluding permissions, timestamps and empty directories. The manifest provides no authentication. These trials are designed for trusted code and synthetic fixtures. Local process isolation cannot contain malicious application code.

To extend Preview, review a registry entry and its packaged product, independent observer and recovery contract together. Include any new artifact types in packaging and engineering fingerprints. Add protected counterexamples to the engineering index and inventory, including lost evidence and an incorrect product that exits successfully. Rehearse through both the installed package and the working tree.
