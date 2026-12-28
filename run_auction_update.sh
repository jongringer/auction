#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
  .venv/bin/python scripts/update_auction.py "$@"
else
  python3 scripts/update_auction.py "$@"
fi
