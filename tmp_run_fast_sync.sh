#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state
exec 9>.sync_state/fast_sync.lock
if ! flock -n 9; then
  echo "=== fast sync skipped busy $(date -u -Iseconds) ==="
  exit 0
fi
set -a
. ./.env
set +a
. venv/bin/activate
echo "=== fast sync start $(date -u -Iseconds) ==="
python manage.py sync-invoices 500 --page 1
python manage.py sync-orders 100
python manage.py sync-payments 7
python manage.py sync-credit-memos 7
python manage.py reconcile-deposits 7 3
if ! python manage.py sync-website-accounts; then
  echo "WARN: sync-website-accounts failed; continuing fast sync" >&2
fi
echo "=== fast sync end $(date -u -Iseconds) ==="
