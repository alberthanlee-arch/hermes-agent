from __future__ import annotations

from datetime import date
from typing import Any


def classify_invoice_status(row: dict[str, Any]) -> str:
    wf = (row.get("workflow_status") or "active").lower()
    if wf == "declined":
        return "declined"
    bal = float(row.get("balance") or 0.0)
    pay_status = (row.get("payment_status") or "").lower()
    due = row.get("due_date")
    if bal <= 0 and pay_status == "paid":
        return "paid"
    if pay_status == "partial" or (pay_status != "paid" and bal > 0 and float(row.get("paid_amount") or 0.0) > 0):
        if due and isinstance(due, date) and due < date.today() and bal > 0:
            return "overdue"
        return "partial"
    if bal > 0 and due and isinstance(due, date) and due < date.today():
        return "overdue"
    return "open"


def assemble_invoice_ship_addr(row: dict[str, Any]) -> str | None:
    parts = []
    a1 = row.get("ship_address1") or ""
    if a1:
        parts.append(a1)
    tail_bits = [p for p in (row.get("ship_city"), row.get("ship_state")) if p]
    tail = ", ".join(tail_bits)
    if tail and row.get("ship_zipcode"):
        tail = tail + " " + row["ship_zipcode"]
    elif row.get("ship_zipcode"):
        tail = row["ship_zipcode"]
    if tail:
        parts.append(tail)
    return ", ".join(parts) if parts else None


def build_invoice_list_row(row: dict[str, Any], *, qty_by_inv=None) -> dict[str, Any]:
    qty_by_inv = qty_by_inv or {}
    rd = dict(row)
    rd["balance"] = float(rd.get("balance") or 0.0)
    rd["paid_amount"] = float(rd.get("paid_amount") or 0.0)
    rd["grand_total"] = float(rd.get("grand_total") or 0.0)
    status = classify_invoice_status(rd)
    return {
        "id": rd.get("invoice_number") or rd.get("id"),
        "erpId": rd.get("id"),
        "company": rd.get("customer_name") or "—",
        "contact": "",
        "addr": assemble_invoice_ship_addr(rd) or "—",
        "orderRef": rd.get("so_reference") or "",
        "invoiceDate": rd["invoice_date"].isoformat() if rd.get("invoice_date") else None,
        "dueDate": rd["due_date"].isoformat() if rd.get("due_date") else None,
        "shipDate": rd["ship_date"].isoformat() if rd.get("ship_date") else None,
        "amount": round(rd["grand_total"], 2),
        "qty": qty_by_inv.get(rd.get("id"), 0),
        "payments": round(rd["paid_amount"], 2),
        "balance": round(rd["balance"], 2),
        "terms": rd.get("terms") or "",
        "paymentType": (rd.get("payment_type") or "").upper(),
        "status": status,
    }
