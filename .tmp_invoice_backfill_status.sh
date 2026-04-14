#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
echo '=== PID ==='
if [[ -f .sync_state/invoice_backfill.pid ]]; then
  pid=$(cat .sync_state/invoice_backfill.pid || true)
  echo "$pid"
  ps -p "$pid" -o pid=,etime=,command= || true
else
  echo 'no pid file'
fi
echo
echo '=== STATE ==='
sed -n '1,220p' .sync_state/invoice_backfill.json 2>/dev/null || echo 'no state'
echo
echo '=== RECENT LOG ==='
tail -n 60 logs/invoice_backfill.log 2>/dev/null || echo 'no log'
