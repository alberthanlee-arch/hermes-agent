from __future__ import annotations

from typing import Any, Callable


def derive_invoice_truth(inv_total: float, total_amount: float) -> tuple[str, float]:
    total_amount = float(total_amount or 0)
    inv_total = float(inv_total or 0)
    if total_amount <= 0:
        return "unknown", 0.0
    overage = inv_total - total_amount
    if inv_total > total_amount + 0.01:
        return "overbilled", overage
    if inv_total + 0.01 >= total_amount:
        return "invoiced", 0.0
    if inv_total > 0:
        return "partial", 0.0
    return "pending", 0.0


def derive_fulfillment(workflow: str | None, inv_total: float, total_amount: float) -> tuple[str, str]:
    workflow = (workflow or "").lower()
    if workflow == "voided":
        return "voided", "Voided"
    truth_state, _ = derive_invoice_truth(inv_total, total_amount)
    if truth_state == "overbilled":
        return "mismatch", "Invoice Mismatch"
    if truth_state == "invoiced":
        return "full", "Invoiced"
    if truth_state == "partial":
        return "partial", "Partial Invoice"
    if workflow == "pending":
        return "draft", "Draft"
    return "pending", "Pending"


def derive_status(workflow: str | None, inv_total: float, total_amount: float) -> str:
    workflow = (workflow or "").lower()
    if workflow == "voided":
        return "voided"
    truth_state, _ = derive_invoice_truth(inv_total, total_amount)
    if truth_state == "overbilled":
        return "invoice_mismatch"
    if truth_state == "invoiced":
        return "invoiced"
    if truth_state == "partial":
        return "partial"
    if workflow == "pending":
        return "draft"
    return "open"


def build_sales_order_list_item(
    row: dict[str, Any],
    *,
    default_addr: dict[str, Any] | None = None,
    contact: dict[str, Any] | None = None,
    fmt_date: Callable[[Any], Any],
    assemble_addr: Callable[[list[str | None]], str | None],
) -> dict[str, Any]:
    default_addr = default_addr or {}
    contact = contact or {}
    ship_addr1 = row.get("ship_to_address1") or default_addr.get("address1")
    ship_city = row.get("ship_to_city") or default_addr.get("city")
    ship_state = row.get("ship_to_state") or default_addr.get("state")
    ship_zip = row.get("ship_to_postal_code") or default_addr.get("postal_code")
    address_line_1 = ship_addr1 or None
    city_line = assemble_addr([ship_city, ship_state])
    if city_line and ship_zip:
        city_line = f"{city_line} {ship_zip}"
    elif ship_zip and not city_line:
        city_line = ship_zip

    inv_total = float(row.get("inv_total") or 0)
    total_amount = float(row.get("total_amount") or 0)
    truth_state, overage_amount = derive_invoice_truth(inv_total, total_amount)
    fulfillment, fulfillment_label = derive_fulfillment(row.get("workflow_status"), inv_total, total_amount)
    status = derive_status(row.get("workflow_status"), inv_total, total_amount)

    po_number = (row.get("customer_po") or "").strip()
    if po_number == ".":
        po_number = ""

    return {
        "id": row.get("id"),
        "so_number": row.get("so_number"),
        "external_gsa_order_id": row.get("external_gsa_order_id"),
        "orderDate": fmt_date(row.get("order_date")),
        "shipDate": fmt_date(row.get("ship_date")),
        "cancelDate": fmt_date(row.get("cancel_date")) if row.get("workflow_status") == "voided" else None,
        "company": row.get("company_name"),
        "address": {
            "line1": address_line_1,
            "line2": city_line,
        },
        "poNumber": po_number or None,
        "salesType": row.get("status") or None,
        "contact": contact.get("name"),
        "phone": contact.get("phone"),
        "amount": total_amount,
        "qty": int(row.get("total_units") or 0),
        "status": status,
        "fulfillment": fulfillment,
        "statusLabel": fulfillment_label,
        "invoicedAmount": inv_total,
        "invoiceTruthState": truth_state,
        "invoiceOverageAmount": round(overage_amount, 2) if overage_amount else 0.0,
    }


def augment_sales_order_detail_state(detail: dict[str, Any], *, workflow_status: str | None, total_amount: float | None) -> dict[str, Any]:
    linked = detail.get("linked_invoices") or []
    inv_total = 0.0
    for inv in linked:
        try:
            inv_total += float(inv.get("matched_amount") or inv.get("grand_total") or 0)
        except Exception:
            pass

    line_total = 0.0
    for line in detail.get("lines") or []:
        try:
            line_total += float(line.get("line_total") or 0)
        except Exception:
            pass

    effective_total = max(float(total_amount or 0), line_total)
    truth_state, overage_amount = derive_invoice_truth(inv_total, effective_total)
    workflow = (workflow_status or "").lower()
    if workflow in ("voided", "void", "cancelled"):
        state = "voided"
    elif inv_total <= 0 or effective_total <= 0:
        state = "pending" if workflow != "draft" else "draft"
    elif inv_total + 0.01 >= effective_total:
        state = "invoiced"
    else:
        state = "partial"

    enriched = dict(detail)
    enriched["invoice_total"] = inv_total
    enriched["effective_total"] = effective_total
    enriched["invoice_truth_state"] = truth_state
    enriched["invoice_overage_amount"] = round(overage_amount, 2)
    enriched["state"] = state
    return enriched
