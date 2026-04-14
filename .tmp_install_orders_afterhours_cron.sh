#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state config
ENV_FILE=/srv/dna-erp/config/orders_backfill_afterhours.env
START_CMD='cd /srv/dna-erp && set -a && . "$ENV_FILE" && set +a && scripts/start_orders_backfill.sh >> logs/orders_backfill_cron.log 2>&1'
STOP_CMD='cd /srv/dna-erp && scripts/stop_orders_backfill.sh >> logs/orders_backfill_cron.log 2>&1'
TMP=$(mktemp)
(crontab -l 2>/dev/null || true) | grep -v 'orders_backfill_afterhours' > "$TMP"
{
  echo '0 22 * * * ENV_FILE=/srv/dna-erp/config/orders_backfill_afterhours.env /bin/bash -lc '\''cd /srv/dna-erp && set -a && . "$ENV_FILE" && set +a && scripts/start_orders_backfill.sh >> logs/orders_backfill_cron.log 2>&1'\'' # orders_backfill_afterhours_start'
  echo '0 6 * * * /bin/bash -lc '\''cd /srv/dna-erp && scripts/stop_orders_backfill.sh >> logs/orders_backfill_cron.log 2>&1'\'' # orders_backfill_afterhours_stop'
} >> "$TMP"
crontab "$TMP"
rm -f "$TMP"
crontab -l
