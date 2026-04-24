#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state
exec 9>.sync_state/catalog_sync.lock
if ! flock -n 9; then
  echo "=== catalog sync skipped busy $(date -u -Iseconds) ==="
  exit 0
fi
set -a
. ./.env
set +a
. venv/bin/activate
echo "=== catalog sync start $(date -u -Iseconds) ==="
python manage.py sync-customers
python manage.py sync-products
python manage.py cleanup-gsa-empty-products
python manage.py sync-browse
echo "=== catalog sync end $(date -u -Iseconds) ==="
