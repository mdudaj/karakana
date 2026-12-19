# Delivery boundary

At EDCS d9d5bf7 the service is undeployed and disabled by default. Use disposable local environments and synthetic inputs per docs/DEVELOPMENT.md. Run ./scripts/check.sh and ./scripts/check-harness.sh separately. Review .github/workflows/foundation.yml for hosted gates. Verify approval for remote changes, live integrations, migrations and rollout independently. Never copy operational settings from LIMS.
