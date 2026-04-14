#!/usr/bin/env python3
import argparse
import json
import logging
import sys
import time
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_STATE = ROOT / ".sync_state" / "invoice_backfill.json"
DEFAULT_STOP = ROOT / ".sync_state" / "invoice_backfill.stop"


def utcnow_iso():
    return datetime.now(timezone.utc).isoformat()


def load_state(path: Path) -> dict:
    if not path.exists():
        return {}
    with suppress(Exception):
        return json.loads(path.read_text())
    return {}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def configure_logging(verbose: bool = False):
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )


def sync_page_window(start_page: int, end_page: int) -> dict:
    from app import create_app, db
    from app.models.invoice import Invoice
    from app.sync.invoice_sync import sync_invoice_list

    app = create_app()
    with app.app_context():
        rows_target = max(1, end_page - start_page + 1) * 25
        before = db.session.query(Invoice).count()
        stats = sync_invoice_list(page_size=rows_target, start_page=start_page, max_pages=(end_page - start_page + 1))
        after = db.session.query(Invoice).count()
        stats.update({
            "start_page": start_page,
            "end_page": end_page,
            "rows_target": rows_target,
            "db_before": before,
            "db_after": after,
        })
        return stats


def main():
    parser = argparse.ArgumentParser(description="Resumable GSA invoice list backfill runner")
    parser.add_argument("--start-page", type=int, default=None)
    parser.add_argument("--page-window", type=int, default=10)
    parser.add_argument("--sleep-seconds", type=int, default=60)
    parser.add_argument("--idle-stop", type=int, default=8)
    parser.add_argument("--max-batches", type=int, default=0)
    parser.add_argument("--state-path", default=str(DEFAULT_STATE))
    parser.add_argument("--stop-file", default=str(DEFAULT_STOP))
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    configure_logging(args.verbose)
    state_path = Path(args.state_path)
    stop_file = Path(args.stop_file)
    state = load_state(state_path)

    next_page = args.start_page or state.get("next_page") or 1
    idle_batches = int(state.get("idle_batches") or 0)
    batch_count = 0

    logging.info("invoice backfill runner starting at page %s (window=%s, idle_stop=%s)", next_page, args.page_window, args.idle_stop)

    while True:
        if stop_file.exists():
            logging.info("stop file present at %s; exiting", stop_file)
            break
        if args.max_batches and batch_count >= args.max_batches:
            logging.info("max_batches=%s reached; exiting", args.max_batches)
            break

        start_page = next_page
        end_page = start_page + args.page_window - 1
        batch_count += 1
        batch_started = utcnow_iso()
        try:
            stats = sync_page_window(start_page, end_page)
        except Exception as exc:
            logging.exception("batch pages %s-%s crashed: %s", start_page, end_page, exc)
            state.update({
                "mode": "invoices",
                "last_error": str(exc),
                "last_batch_started_at": batch_started,
                "last_batch_completed_at": utcnow_iso(),
                "next_page": start_page,
            })
            save_state(state_path, state)
            raise

        created = int(stats.get("created") or 0)
        if created == 0:
            idle_batches += 1
        else:
            idle_batches = 0

        next_page = end_page + 1
        state.update({
            "mode": "invoices",
            "last_error": None,
            "last_batch_started_at": batch_started,
            "last_batch_completed_at": utcnow_iso(),
            "last_batch": stats,
            "idle_batches": idle_batches,
            "next_page": next_page,
            "batch_count": batch_count,
        })
        save_state(state_path, state)

        logging.info(
            "batch done pages=%s-%s created=%s updated=%s errors=%s db_after=%s idle=%s next_page=%s",
            start_page, end_page, stats.get("created"), stats.get("updated"), stats.get("errors"), stats.get("db_after"), idle_batches, next_page,
        )

        if idle_batches >= args.idle_stop:
            logging.info("idle stop reached (%s consecutive zero-create batches); exiting", idle_batches)
            break

        time.sleep(max(args.sleep_seconds, 1))

    return 0


if __name__ == "__main__":
    sys.exit(main())
