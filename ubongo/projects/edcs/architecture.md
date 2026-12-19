# Service boundaries

Read EDCS docs/design/architecture.md and docs/design/service-layout.md. The Django service lives under src/edcs. Tenancy, identity, access, studies, forms and shell are separate apps. EDCS and LIMS own their own private data. Use one organization per tenant and explicit grants.

For source preservation, inactive artifacts and the private job ledger see docs/F2_A.md, docs/F2_B_REGISTRY.md and docs/F2_B_JOBS_S1.md. Use tests/test_job_contracts.py for queue inputs. Use the governed database lane for transaction and migration claims.
