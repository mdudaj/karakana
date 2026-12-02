# Sustainability Monitoring and Reporting Platform Deployment

CRDB production acceptance has not been verified.

## Current CRDB UAT checkpoint - 2 December 2026

Use the [merged portable continuation](https://github.com/mdudaj/ent-meal/blob/da07cd1403b9aedb2473f2cabbae4dc2856cead7/docs/deployment/ubuntu-continuation-2026-12-02.md)
from ent-meal PR177, squash `da07cd1`. This supersedes the historical paused
state below. No new application image or server update follows from these docs.

- Source/image remain `fe0268f` / `sha256:66f2f9a52e955d27ec3fadf64488089b55f68de52b131fdd670c05cb04aa4dcf`.
  Last application-update ledger: 124, zero pending. LDAP assessment remains active
  with app MFA enforcement disabled; named sign-in feedback is unconfirmed.
- Local preview is active: user 81, `uat.developer@example.invalid`, Executive
  Viewer only, synthetic organization/programme 21. Strict HTTPS sign-in, CSRF,
  synthetic reads, foreign/admin/write/download denials, session revocation,
  fresh sign-in and logout passed. Use `/accounts/local-uat/` in a private window.
  John's superuser is preserved; it is not this local identity.
- Jovina 61 is staff/superuser and retains sixteen HQ/SFU invitation pairs,
  with independent approval. Peter Lyimo 82 is an active System Administrator,
  staff/superuser, AD username `plyimo`, binding 21 and no usable local password.
  ICT Unit 22 was created beneath HQ 1. Jovina and Magreth 62 moved to ICT;
  Magreth remains nonstaff/nonsuper and retains TACATDP access through ICT's
  programme 1 grant. Hailo stays in SFU 2. Passwords, roles and existing AD
  bindings were preserved; moved users must sign in again. No new ICT invitation
  delegation was added. Do not infer workflow authority from superuser flags.
- Eight outer archives were checksum-verified under
  `/srv/ent-meal/archive-offload-20261202` before exact home copies were removed.
  Nested kit images, Podman storage, private inputs/TLS and receipts remain.
  Home free space was confirmed as 3039 MiB. Do not repeat cleanup.
- Final receipts are under `/srv/ent-meal/staging-r1-update-20261201/`:
  `local-preview-active.json`, `jovina-access-20261202/success.json` and
  `peter-ict-provisioning-20261202/success.json`. Preserve the qualified cache
  CID/start and its original receipt; no cache restart/rearm was performed.
- The reported December 2 12:49 access incident remains unexplained. Later
  Windows normal-domain strict HTTPS and server 8443 health/readiness/login
  passed. Corrected journals were empty; firewall queries were denied and server
  normal DNS remains unresolved. Do not infer historical cause from current
  health or attribute it to disk, VPN or DNS without evidence.

Next Ubuntu task: scope/design review for **R1-ACCESS-05**, the owner's local UAT
administrator follow-up. Keep the deployed read-only ADR 0144 contract active
until the revised scope and implementation are reviewed. Existing access
increments are already integrated; do not repeat them. Contact email convention
awaits confirmation and must not be inferred from AD names. SMTP stays outside
UAT scope; backup, reboot and production security acceptance remain unverified.

Reusable operator corrections: repeated verification must append distinct receipt
names rather than collide with an exclusive original. Preserve committed progress
and complete postchecks without recreating accounts or restarting services.
Close descriptors for removed files before measuring reclaimed space; the first
archive report measured zero while its descriptors were open. Later confirmation
established the recovered space. These recording errors do not prove app failure.

## Historical CRDB UAT checkpoint - 1 December 2026

Use the [portable Ubuntu continuation](https://github.com/mdudaj/ent-meal/blob/7c32fc7764911bc7bd94b9a7e6ee3628f85f575f/docs/deployment/ubuntu-continuation-2026-12-01.md)
from ent-meal PR175 and its text correction in PR176, latest squash `7c32fc7`.
It supersedes older deployment and next-task statements below. PR171-174 are
integrated and the December 1 candidate is deployed; do not repeat their work.

- Last confirmed application source: `fe0268f7c07b18119aef02994c8e9037d3625df9`;
  image `sha256:66f2f9a52e955d27ec3fadf64488089b55f68de52b131fdd670c05cb04aa4dcf`.
  Oracle ledger 124, zero pending after the two reviewed accounts migrations.
- LDAP-only UAT assessment mode is active with app MFA enforcement `disabled`;
  central policy `d059be88c49a4cbb856f54bae6647370` matched the deployed settings.
  Server HTTPS/static and 32 native route checks passed. Existing accounts,
  roles and three AD bindings were preserved. Human sign-in remains unconfirmed.
- Server access was lost; renewed approval is pending. **Pause server work.**
  The local-preview command was supplied but no result was returned. Its
  execution, commit and service outcome are **unknown**. Do not assume it never
  ran or that the web services remain active.
- On reconnect, use the prepared read-only `RESUME-CHECK.txt` and inspect
  `local-preview-active.json` and `local-preview-activation-20261201/` under
  `/srv/ent-meal/staging-r1-update-20261201/`. Preserve attempts; do not blindly
  rerun activation, recreate users, reset passwords, restore units or rearm cache.
- The authorized preview is one local-only Executive Viewer account,
  `uat.developer@example.invalid`, with synthetic scope. John's superuser account
  remains preserved; this feature does not provide local administrator access.
  `/accounts/local-uat/` is unavailable when disabled or already authenticated.
- Home cleanup remains pending. Preserve active/rollback images, private inputs,
  TLS material and receipts; review immutable archive offloading instead of
  broad pruning. SMTP is outside UAT scope. Backup, actual reboot and production
  security acceptance have not been verified.

Continue offline Ubuntu preparation while access is pending. The system design
document review is separate; LDAP-only assessment is not an implemented
bank-managed MFA adapter. The tracked checkpoint carries essential facts across
clones; Windows operator files and ignored runtime handoffs remain outside Git.

Operator lessons: Podman's Go-template container ID is `.ID`, while full JSON
uses `Id`. Compare structured timestamps without whitespace splitting. Windows
PowerShell stdin replaced non-ASCII punctuation in a generated document; verify
saved bytes and use UTF-8 patches or escaped Unicode for that pipeline.

## Historical CRDB UAT continuation — 16 November 2026

Use the [portable Ubuntu handoff](https://github.com/mdudaj/ent-meal/blob/f83d374c1d923dbd2cbaceb40aa2b46b960f5b5f/docs/deployment/ubuntu-continuation-2026-11-16.md)
from ent-meal PR142, squash `f83d374`. It supersedes older active-task statements
below; retain prior checkpoints as history.

Local UAT preview remains available and LDAP is inactive. The detailed bind at
12:41:15 UTC passed strict TLS, then returned LDAP49/AD52e; no search ran. The
[sanitized evidence](https://github.com/mdudaj/ent-meal/blob/f83d374c1d923dbd2cbaceb40aa2b46b960f5b5f/docs/deployment/evidence/ldap-bind-2026-11-16.json)
records the result. Next: review ICT confirmation of the current bind identity
and credential pairing/account state before another controlled attempt. Preserve
local preview and prior attempt records. Normal DNS and end-user identity/recovery
remain separate; SMTP is outside UAT scope. Windows no-credential TCP/strict TLS
checks passed, but its native LDAP credential path remains unqualified.

The owner confirms newer documents were regenerated in Ubuntu and shared. The
110 superseded Windows-generated files are preserved in a verified external ZIP
with a [committed provenance note and manifest](https://github.com/mdudaj/ent-meal/blob/f83d374c1d923dbd2cbaceb40aa2b46b960f5b5f/docs/archive/windows-generated-documents-2026-11-16.md).
Do not regenerate or restore those historical copies just to resume. Current
requirements/design/hosting sources govern. No new app deployment, credential
storage or authentication activation occurred during this archive/handoff task.

## Historical CRDB UAT continuation — 23 October2026

The owner's Windows-to-Ubuntu checkpoint is committed in ent-meal main through
[PR99](https://github.com/mdudaj/ent-meal/pull/99), squash `80aa22b`.
Start with the [immutable source checkpoint](https://github.com/mdudaj/ent-meal/blob/80aa22b45f6631e8b80022e711d0d934497c8c68/docs/deployment/ubuntu-continuation-2026-10-23.md)
or its path `docs/deployment/ubuntu-continuation-2026-10-23.md` after fetching
application main. Do not require Windows-only ignored runtime artifacts or rerun
the older pinned builder/database bootstrap merely to resume in Ubuntu.

The current UAT release is `entmeal-uat-preview-20261022` on rootless Podman/systemd
at SMPAPP. Server TLS smoke passed. Lingering, boot dependencies, restart-on-failure
and runtime/permanent443 forwarding were configured. Windows TCP still times out;
browser admin sign-in and actual logout/reboot/failure recovery remain unverified.
The zero-header capture has a client-overlap caveat; no specific network cause is
proved. CRDB access has only been established from Windows/CyberArk.

Latest workbook edits and original history are versioned. Portfolio simplification,
fixture conversion and the generic deployment CLI remain follow-ups. The old
NIMR GitHub workflow remains manually disabled, with zero runners at the last check.
Preferred CI/CD direction is hosted tests/Oracle-inclusive builds plus conditional
internal deployment-only execution. Next Ubuntu task can prepare isolated CI;
runner registration/CD still require the unrun SMPAPP GitHub egress probe and a
guarded running-release update/identity contract. Source integration is not site
acceptance and does not clear Oracle/security holds or erase attempt fences.

## Historical NIMR preview access and release verification

As of 28 September 2026, the preview runs in the `msmt-02` GitOps cluster.
Verify its public surface before connecting VPN: HTTPS `/healthz/`, `/readyz/`,
login and a known static asset;
then an invented, absent `/media/` key. Record TLS validation, status and whether
the media response comes from Django or the static sidecar. A 404 for an absent
key is route evidence only; it does not prove that a stored private file is safe.
Check HTTP-to-HTTPS redirect separately. The 28 September 2026 public check still
found an HTTP login page, so that FR-13 gate remains open.

For internal cluster inspection, the previously verified path is the approved VPN,
then the local SSH alias `nimrhqs-cluster`, then `kubectl` on remote host `msmt-02`
with remote context `default`. **An empty local `kubectl` context is expected and
does not mean cluster access is unavailable.** The local runtime record
`.karakana/deliveries/ent-meal/20260928-fr05a-session-lifecycle/ssh-verification.md`
records the working read-only route. Verify the alias, remote hostname and context
again after the user connects VPN; do not assume the older observation remains
current. Inspect only the Argo Application `argocd/msmt-02-ent-meal`, the
`ent-meal` Deployment image/ready conditions and needed migration status. Avoid
Secrets, environment dumps, private records and mutating `kubectl` commands.

The VPN previously changed DNS for the public preview hostname and led to a
filtering/block page; this was recorded in the local runtime file
`.karakana/deliveries/ent-meal/20260927-page-loading/vpn-router-continuation.md`.
Keep public and VPN-path findings separate. If the SSH alias fails after VPN,
diagnose network access with the platform operator instead of inventing a new
local kubeconfig requirement or treating it as an application outage.

To finish FR-11/FR-13a, use a newly created, harmless test-only attachment in a
synthetic application record. Prove the direct `/media/<that-file-key>` URL is
denied, the authorized app download works and an unrelated actor is denied;
remove only the synthetic record/file through its governed path. Do not probe
existing client file keys. The `ent-meal` source record
`docs/delivery/2026-09-28-fr11-fr13a-private-media-gitops.md`
and latest `ent-meal` handoff carry the current release state; recheck them before
acting. Public checks, remote read-only inspection and target file creation are
distinct authorization steps.

## Development target

Local development should run with:

- Python 3.14 currently available on this machine.
- Django 6.0.5.
- django-viewflow 2.2.15.
- PostgreSQL 18 via Docker Compose.
- Redis 8 via Docker Compose.
- SQLite fallback for fast scaffold checks and tests.

## Verification commands

From `/home/jmduda/KodeX/ent-meal`:

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --noinput
.venv/bin/pytest -q
```

## Deployment constraints

- Do not deploy until CRDB confirms the target environment and Microsoft tenant permissions.
- Do not commit `.env`, tenant secrets, Graph credentials, database passwords, or private keys.
- Treat Microsoft Entra, Graph, and Power BI settings as environment configuration.
