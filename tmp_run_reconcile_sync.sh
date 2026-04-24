#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state
exec 9>.sync_state/reconcile_sync.lock
if ! flock -n 9; then
  echo "=== reconcile sync skipped busy $(date -u -Iseconds) ==="
  exit 0
fi
set -a
. ./.env
set +a
. venv/bin/activate
echo "=== reconcile sync start $(date -u -Iseconds) ==="
for p in $(seq 1 10); do
  python manage.py sync-invoices 500 --page "$p"
done
python manage.py reconcile-invoices --page 1 --page-size 500 --max-missing 3
python manage.py reconcile-orders --page-size 500 --max-pages 50
python manage.py reconcile-payments 30 3
python manage.py reconcile-credit-memos 30 3
python manage.py reconcile-deposits 30 3
echo "=== reconcile sync end $(date -u -Iseconds) ==="
