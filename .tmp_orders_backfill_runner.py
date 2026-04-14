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
DEFAULT_STATE = ROOT / ".sync_state" / "orders_backfill.json"
DEFAULT_STOP = ROOT / ".sync_state" / "orders_backfill.stop"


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
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )


def sync_page_window(start_page: int, end_page: int) -> dict:
    from app import create_app, db
    from app.gsa.web_session import get_sales_order_ids, get_sales_order_header, get_sales_order_lines
    from app.models.sales_order import SalesOrder, SalesOrderLine
    from app.models.customer import CustomerAccount

    app = create_app()
    with app.app_context():
        order_ids = get_sales_order_ids(max_pages=end_page, start_page=start_page)
        total = len(order_ids)
        logging.info("discovered %s candidate orders from pages %s-%s", total, start_page, end_page)

        synced = 0
        skipped = 0
        errors = 0
        for i, (gsa_order_id, so_number) in enumerate(order_ids, 1):
            existing = SalesOrder.query.filter_by(external_gsa_order_id=gsa_order_id).first()
            if existing:
                skipped += 1
                continue
            try:
                header = get_sales_order_header(gsa_order_id)
                lines = get_sales_order_lines(gsa_order_id)
                order = SalesOrder(
                    external_gsa_order_id=header["external_gsa_order_id"],
                    so_number=header.get("so_number") or so_number or f"SO1{gsa_order_id}",
                    external_gsa_customer_id=header.get("external_gsa_customer_id"),
                    company_name=header.get("company_name"),
                    status=header.get("status"),
                    order_date=header.get("order_date"),
                    ship_date=header.get("ship_date"),
                    cancel_date=header.get("cancel_date"),
                    customer_po=header.get("customer_po"),
                    payment_terms=header.get("payment_terms"),
                    ship_method=header.get("ship_method"),
                    ship_account=header.get("ship_account", ""),
                    tier_level=header.get("tier_level"),
                    memo=header.get("memo"),
                    subtotal=header.get("subtotal") or 0,
                    tax_amount=header.get("tax_amount") or 0,
                    shipping_amount=header.get("shipping_amount") or 0,
                    total_amount=header.get("total_amount") or 0,
                    total_units=header.get("total_units") or sum(l.get("qty_ordered", 0) for l in lines),
                    line_count=len(lines),
                    sync_source="gsa-web-scrape",
                    last_gsa_sync_at=datetime.now(timezone.utc),
                )
                if order.external_gsa_customer_id:
                    cust = CustomerAccount.query.filter_by(
                        external_gsa_customer_id=order.external_gsa_customer_id
                    ).first()
                    if cust:
                        order.customer_account_id = cust.id
                db.session.add(order)
                db.session.flush()
                for line_data in lines:
                    db.session.add(SalesOrderLine(
                        order_id=order.id,
                        item_code=line_data.get("item_code"),
                        color_code=line_data.get("color_code"),
                        color_name=line_data.get("color_name"),
                        qty_ordered=line_data.get("qty_ordered") or 0,
                        unit_price=line_data.get("unit_price") or 0,
                        line_total=line_data.get("line_total") or 0,
                        sort_order=line_data.get("sort_order") or 0,
                    ))
                synced += 1
                if i % 20 == 0:
                    db.session.commit()
                    logging.info("progress %s/%s (%s new, %s skipped, %s errors)", i, total, synced, skipped, errors)
            except Exception as exc:
                errors += 1
                db.session.rollback()
                logging.warning("failed order %s: %s", gsa_order_id, exc)

        db.session.commit()
        db_total_orders = SalesOrder.query.count()
        db_total_lines = SalesOrderLine.query.count()
        return {
            "start_page": start_page,
            "end_page": end_page,
            "discovered": total,
            "synced": synced,
            "skipped": skipped,
            "errors": errors,
            "db_total_orders": db_total_orders,
            "db_total_lines": db_total_lines,
        }


def main():
    parser = argparse.ArgumentParser(description="Resumable GSA sales-order backfill runner")
    parser.add_argument("--start-page", type=int, default=None)
    parser.add_argument("--page-window", type=int, default=9)
    parser.add_argument("--sleep-seconds", type=int, default=45)
    parser.add_argument("--idle-stop", type=int, default=8, help="stop after this many consecutive zero-new batches")
    parser.add_argument("--max-batches", type=int, default=0, help="0 means run until idle-stop/stop-file")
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

    logging.info("orders backfill runner starting at page %s (window=%s, idle_stop=%s)", next_page, args.page_window, args.idle_stop)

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
                "mode": "orders",
                "last_error": str(exc),
                "last_batch_started_at": batch_started,
                "last_batch_completed_at": utcnow_iso(),
                "next_page": start_page,
            })
            save_state(state_path, state)
            raise

        if stats["synced"] == 0:
            idle_batches += 1
        else:
            idle_batches = 0

        next_page = end_page + 1
        state.update({
            "mode": "orders",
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
            "batch done pages=%s-%s discovered=%s synced=%s skipped=%s errors=%s db_orders=%s idle=%s next_page=%s",
            start_page, end_page, stats["discovered"], stats["synced"], stats["skipped"], stats["errors"], stats["db_total_orders"], idle_batches, next_page,
        )

        if idle_batches >= args.idle_stop:
            logging.info("idle stop reached (%s consecutive zero-new batches); exiting", idle_batches)
            break

        time.sleep(max(args.sleep_seconds, 1))

    return 0


if __name__ == "__main__":
    sys.exit(main())
