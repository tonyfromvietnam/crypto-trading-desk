#!/usr/bin/env bash
# Back up the desk's data (balances, trade history, LLM costs) — not secrets.
# Keeps the newest KEEP archives (default 14) in backups/.
# Run daily from cron, e.g.:  15 3 * * * cd ~/crypto-trading-desk && ./scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
KEEP="${KEEP:-14}"
mkdir -p backups
stamp="$(date -u +%Y%m%d-%H%M%S)"
tar -czf "backups/data-${stamp}.tar.gz" data
ls -1t backups/data-*.tar.gz | tail -n +"$((KEEP + 1))" | xargs -r rm --
echo "backup: backups/data-${stamp}.tar.gz ($(ls backups/data-*.tar.gz | wc -l) kept)"
