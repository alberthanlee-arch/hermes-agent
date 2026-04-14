"""One-way GSA → ERP invoice sync bridge.

Pulls invoices from GSA admin web UI (HTML scraping), transforms field
mappings, and upserts into ERP. Never writes back to GSA.

Sync strategies:
  - sync_invoice_list(): Pull invoice list page for summary data (up to 10k)
  - sync_invoice_details(): Enrich invoices with header fields + line items
  - sync_all_invoices(): Full two-phase sync (list then detail)
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from app import db
from app.gsa.web_session import (
    get_invoice_list,
    get_invoice_detail,
    get_invoice_line_items,
    _parse_date,
)
from app.models.invoice import Invoice, InvoiceLineItem
from app.models.customer import CustomerAccount

log = logging.getLogger(__name__)


def _utcnow():
    return datetime.now(timezone.utc)


def _safe_decimal(val, default=Decimal("0")):
    if val is None:
        return default
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val).replace("$", "").replace(",", "").strip() or "0")
    except (InvalidOperation, ValueError):
        return default


def _compute_payment_status(paid_amount, balance):
    """Derive payment status from paid/balance amounts."""
    if balance and balance > 0:
        if paid_amount and paid_amount > 0:
            return "partial"
        return "unpaid"
    return "paid"


def _link_customer(gsa_customer_id):
    """Find ERP customer_account_id for a GSA customer ID."""
    if not gsa_customer_id:
        return None
    cust = CustomerAccount.query.filter_by(
        external_gsa_customer_id=gsa_customer_id
    ).first()
    return cust.id if cust else None


def sync_invoice_list(page_size=10000, start_page=1, max_pages=None):
    """Phase 1: Sync invoice list from GSA /Invoice/List.

    Scrapes paginated invoice list pages for summary data (number, customer,
    dates, amounts). Upserts into invoices table.

    Args:
        page_size: target number of invoice rows to fetch
        start_page: first GSA Invoice/List page to scan
        max_pages: optional max number of pages to scan from start_page

    Returns dict with sync stats.
    """
    log.info(
        "Fetching invoice list from GSA (rows=%s, start_page=%s, max_pages=%s)...",
        page_size,
        start_page,
        max_pages,
    )
    invoice_rows = get_invoice_list(
        page_size=page_size,
        timeout=180,
        start_page=start_page,
        max_pages=max_pages,
    )
    log.info(f"Found {len(invoice_rows)} invoices in GSA list window")

    created = 0
    updated = 0
    errors = 0

    for i, row in enumerate(invoice_rows):
        inv_num = row.get("invoice_number")
        if not inv_num:
            continue

        try:
            existing = Invoice.query.filter_by(invoice_number=inv_num).first()
            gsa_cust_id = row.get("gsa_customer_id")

            if existing:
                # Update summary fields
                existing.grand_total = row.get("grand_total", existing.grand_total)
                existing.paid_amount = row.get("paid_amount", existing.paid_amount)
                existing.balance = row.get("balance", existing.balance)
                if row.get("customer_name"):
                    existing.customer_name = row["customer_name"]
                if gsa_cust_id:
                    existing.external_gsa_customer_id = gsa_cust_id
                if row.get("invoice_date"):
                    existing.invoice_date = row["invoice_date"]
                if row.get("due_date"):
                    existing.due_date = row["due_date"]
                if row.get("so_reference"):
                    existing.so_reference = row["so_reference"]
                existing.payment_status = _compute_payment_status(
                    existing.paid_amount, existing.balance
                )
                existing.last_synced_at = _utcnow()
                # Link customer if not linked yet
                if gsa_cust_id and not existing.customer_account_id:
                    existing.customer_account_id = _link_customer(gsa_cust_id)
                updated += 1
            else:
                inv = Invoice(
                    invoice_number=inv_num,
                    customer_name=row.get("customer_name", ""),
                    external_gsa_customer_id=gsa_cust_id,
                    invoice_date=row.get("invoice_date"),
                    due_date=row.get("due_date"),
                    so_reference=row.get("so_reference"),
                    grand_total=row.get("grand_total", Decimal("0")),
                    paid_amount=row.get("paid_amount", Decimal("0")),
                    balance=row.get("balance", Decimal("0")),
                    sync_source="gsa-web-scrape",
                    last_synced_at=_utcnow(),
                )
                inv.payment_status = _compute_payment_status(
                    inv.paid_amount, inv.balance
                )
                inv.customer_account_id = _link_customer(gsa_cust_id)
                db.session.add(inv)
                created += 1

            # Commit in batches
            if (i + 1) % 100 == 0:
                db.session.commit()
                log.info(f"  List progress: {i + 1}/{len(invoice_rows)}")

        except Exception as e:
            log.warning(f"Failed to sync invoice {inv_num}: {e}")
            db.session.rollback()
            errors += 1

    db.session.commit()
    stats = {"created": created, "updated": updated, "errors": errors,
             "total_in_gsa": len(invoice_rows)}
    log.info(f"Invoice list sync done: {stats}")
    return stats


def sync_invoice_details(limit=None, skip_enriched=True, batch_size=20):
    """Phase 2: Enrich invoices with header fields + line items.

    Fetches /Invoice/Detail/{number} and /Invoice/OrderDetail/{number}
    for each invoice in the ERP database.

    Args:
        limit: Max invoices to process (None = all)
        skip_enriched: If True, skip invoices that already have line items
        batch_size: Commit every N invoices
    """
    query = Invoice.query.order_by(Invoice.invoice_date.desc())

    if skip_enriched:
        # Only process invoices that have no line items yet
        enriched_ids = db.session.query(InvoiceLineItem.invoice_id).distinct()
        query = query.filter(~Invoice.id.in_(enriched_ids))

    if limit:
        query = query.limit(limit)

    invoices = query.all()
    total = len(invoices)
    log.info(f"Detail sync: {total} invoices to enrich"
             f" (skip_enriched={skip_enriched}, limit={limit})")

    enriched = 0
    line_items_total = 0
    errors = 0

    for i, inv in enumerate(invoices):
        try:
            # Fetch header fields
            fields = get_invoice_detail(inv.invoice_number)
            if fields:
                inv.po_number = fields.get("PONumber") or inv.po_number
                inv.ship_date = _parse_date(fields.get("ShipDate"))
                inv.due_date = _parse_date(fields.get("DueDate")) or inv.due_date
                inv.invoice_date = _parse_date(fields.get("InvoiceDate")) or inv.invoice_date
                inv.ship_address1 = fields.get("ShipAddress1") or inv.ship_address1
                inv.ship_address2 = fields.get("ShipAddress2") or inv.ship_address2
                inv.ship_city = fields.get("ShipCity") or inv.ship_city
                inv.ship_state = fields.get("ShipState") or inv.ship_state
                inv.ship_zipcode = fields.get("ShipZipcode") or inv.ship_zipcode
                inv.ship_country = fields.get("ShipCountry") or inv.ship_country
                inv.ship_account = fields.get("ShipAccount") or inv.ship_account
                inv.ship_boxes = fields.get("ShipBoxes") or inv.ship_boxes
                inv.ship_weight = fields.get("ShipWeight") or inv.ship_weight
                inv.tracking_no = fields.get("TrackingNo") or inv.tracking_no
                inv.terms = fields.get("Terms_text") or inv.terms
                inv.payment_type = fields.get("PaymentType_text") or inv.payment_type
                inv.sales_type = fields.get("SalesType_text") or inv.sales_type
                inv.tier_level = fields.get("CustomerTierLevel_text") or inv.tier_level
                inv.ship_method = fields.get("ShipMethod_text") or inv.ship_method
                inv.private_memo = fields.get("PrivateMemo") or inv.private_memo
                inv.open_memo = fields.get("OpenMemo") or inv.open_memo

                # Discount amount
                dv = fields.get("DiscountValue", "")
                if dv:
                    inv.discount_amount = _safe_decimal(dv)

                # Customer ID from detail
                cust_id = fields.get("CustomerVendorId")
                if cust_id:
                    try:
                        inv.external_gsa_customer_id = int(cust_id)
                        if not inv.customer_account_id:
                            inv.customer_account_id = _link_customer(int(cust_id))
                    except (ValueError, TypeError):
                        pass

            # Fetch line items
            items = get_invoice_line_items(inv.invoice_number)
            if items:
                # Replace existing line items
                InvoiceLineItem.query.filter_by(invoice_id=inv.id).delete()
                for item_data in items:
                    line = InvoiceLineItem(
                        invoice_id=inv.id,
                        item_code=item_data["item_code"],
                        color=item_data.get("color", ""),
                        description=item_data.get("description", ""),
                        breakdown=item_data.get("breakdown", ""),
                        quantity=item_data.get("quantity", 0),
                        unit_price=item_data.get("unit_price", Decimal("0")),
                        line_amount=item_data.get("line_amount", Decimal("0")),
                        so_reference=item_data.get("so_reference", ""),
                        sort_order=item_data.get("sort_order", 0),
                    )
                    db.session.add(line)
                    line_items_total += 1

            inv.last_synced_at = _utcnow()
            enriched += 1

            if (i + 1) % batch_size == 0:
                db.session.commit()
                log.info(f"  Detail progress: {i + 1}/{total} "
                         f"({enriched} enriched, {line_items_total} lines)")

        except Exception as e:
            log.warning(f"Failed to enrich invoice {inv.invoice_number}: {e}")
            db.session.rollback()
            errors += 1

    db.session.commit()
    stats = {"enriched": enriched, "line_items": line_items_total,
             "errors": errors, "total_processed": total}
    log.info(f"Invoice detail sync done: {stats}")
    return stats


def sync_all_invoices(page_size=10000, detail_limit=None, skip_enriched=True):
    """Full two-phase invoice sync.

    Phase 1: List sync (summary data from /Invoice/List)
    Phase 2: Detail sync (header fields + line items for each invoice)
    """
    log.info("=== Starting full invoice sync ===")

    list_stats = sync_invoice_list(page_size=page_size)

    detail_stats = sync_invoice_details(
        limit=detail_limit,
        skip_enriched=skip_enriched,
    )

    combined = {
        "list": list_stats,
        "detail": detail_stats,
    }
    log.info(f"=== Full invoice sync complete: {combined} ===")
    return combined
