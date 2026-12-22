#!/usr/bin/env bash
# No handoff creation, model launch or network calls.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if [[ -x .venv/bin/karakana ]]; then
    exec .venv/bin/karakana handoff outcome --project karakana --hook
elif command -v karakana >/dev/null; then
    exec karakana handoff outcome --project karakana --hook
fi
echo '{}'
