#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p .sync_state
touch .sync_state/invoice_backfill.stop
if [[ -f .sync_state/invoice_backfill.pid ]]; then
  pid=$(cat .sync_state/invoice_backfill.pid || true)
  if [[ -n "${pid}" ]] && kill -0 "$pid" 2>/dev/null; then
    echo "stop requested for pid $pid"
  else
    echo "stop file written; no live pid found"
  fi
else
  echo "stop file written"
fi
