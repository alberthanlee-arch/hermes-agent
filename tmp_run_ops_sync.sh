#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state
exec 9>.sync_state/ops_sync.lock
if ! flock -n 9; then
  echo "=== ops sync skipped busy $(date -u -Iseconds) ==="
  exit 0
fi
set -a
. ./.env
set +a
. venv/bin/activate
echo "=== ops sync start $(date -u -Iseconds) ==="
python manage.py sync-pos
python manage.py reconcile-inventory
echo "=== ops sync end $(date -u -Iseconds) ==="
