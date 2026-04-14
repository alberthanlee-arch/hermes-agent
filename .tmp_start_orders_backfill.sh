#!/usr/bin/env bash
set -euo pipefail
cd /srv/dna-erp
mkdir -p logs .sync_state
if [[ -f .sync_state/orders_backfill.pid ]]; then
  existing_pid=$(cat .sync_state/orders_backfill.pid || true)
  if [[ -n "${existing_pid}" ]] && kill -0 "${existing_pid}" 2>/dev/null; then
    echo "orders backfill already running as pid ${existing_pid}"
    exit 0
  fi
fi
rm -f .sync_state/orders_backfill.stop
: "${PAGE_WINDOW:=9}"
: "${SLEEP_SECONDS:=45}"
: "${IDLE_STOP:=8}"
: "${MAX_BATCHES:=0}"
: "${START_PAGE:=}"
CMD="python scripts/orders_backfill_runner.py --page-window ${PAGE_WINDOW} --sleep-seconds ${SLEEP_SECONDS} --idle-stop ${IDLE_STOP} --max-batches ${MAX_BATCHES}"
if [[ -n "${START_PAGE}" ]]; then
  CMD+=" --start-page ${START_PAGE}"
fi
nohup bash -lc '
  set -a
  . ./.env
  set +a
  . venv/bin/activate
  '"${CMD}"'
' >> logs/orders_backfill.log 2>&1 < /dev/null &
echo $! | tee .sync_state/orders_backfill.pid
