from __future__ import annotations


def _iso(value):
    return value.isoformat() if value else None


def _money_str(value):
    return str(value) if value else "0.00"


def _money_float(value):
    return float(value or 0)


def build_staff_invoice_summary(inv):
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "customer_name": inv.customer_name,
        "external_gsa_customer_id": inv.external_gsa_customer_id,
        "customer_account_id": inv.customer_account_id,
        "invoice_date": _iso(inv.invoice_date),
        "due_date": _iso(inv.due_date),
        "po_number": inv.po_number,
        "so_reference": inv.so_reference,
        "grand_total": _money_str(inv.grand_total),
        "paid_amount": _money_str(inv.paid_amount),
        "balance": _money_str(inv.balance),
        "payment_status": inv.payment_status,
        "workflow_status": inv.workflow_status,
        "last_seen_in_gsa_at": _iso(inv.last_seen_in_gsa_at),
        "missing_upstream_count": inv.missing_upstream_count,
        "last_synced_at": _iso(inv.last_synced_at),
    }


def build_staff_invoice_detail(inv):
    result = build_staff_invoice_summary(inv)
    result.update({
        "ship_date": _iso(inv.ship_date),
        "discount_amount": _money_str(inv.discount_amount),
        "ship_amount": _money_str(inv.ship_amount),
        "ship_method": inv.ship_method,
        "ship_address1": inv.ship_address1,
        "ship_address2": inv.ship_address2,
        "ship_city": inv.ship_city,
        "ship_state": inv.ship_state,
        "ship_zipcode": inv.ship_zipcode,
        "ship_country": inv.ship_country,
        "ship_account": inv.ship_account,
        "tracking_no": inv.tracking_no,
        "terms": inv.terms,
        "payment_type": inv.payment_type,
        "sales_type": inv.sales_type,
        "tier_level": inv.tier_level,
        "private_memo": inv.private_memo,
        "open_memo": inv.open_memo,
        "line_items": [
            {
                "id": li.id,
                "item_code": li.item_code,
                "color": li.color,
                "description": li.description,
                "breakdown": li.breakdown,
                "quantity": li.quantity,
                "unit_price": _money_str(li.unit_price),
                "line_amount": _money_str(li.line_amount),
                "so_reference": li.so_reference,
            }
            for li in inv.line_items
        ],
    })
    return result


def build_ajapp_invoice_detail(inv, *, ship_qty=0):
    line_items = [
        {
            "id": li.id,
            "item_code": li.item_code,
            "color": li.color,
            "description": li.description,
            "breakdown": li.breakdown,
            "quantity": li.quantity,
            "unit_price": _money_float(li.unit_price),
            "line_amount": _money_float(li.line_amount),
            "so_reference": li.so_reference,
        }
        for li in inv.line_items
    ]
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "customer_name": inv.customer_name,
        "external_gsa_customer_id": inv.external_gsa_customer_id,
        "invoice_date": _iso(inv.invoice_date),
        "due_date": _iso(inv.due_date),
        "ship_date": _iso(inv.ship_date),
        "po_number": inv.po_number,
        "so_reference": inv.so_reference,
        "grand_total": _money_float(inv.grand_total),
        "paid_amount": _money_float(inv.paid_amount),
        "balance": _money_float(inv.balance),
        "discount_amount": _money_float(inv.discount_amount),
        "ship_amount": _money_float(inv.ship_amount),
        "payment_status": inv.payment_status,
        "payment_type": inv.payment_type,
        "terms": inv.terms,
        "sales_type": inv.sales_type,
        "tier_level": inv.tier_level,
        "tracking_no": inv.tracking_no,
        "ship_method": inv.ship_method,
        "ship_address1": inv.ship_address1,
        "ship_address2": inv.ship_address2,
        "ship_city": inv.ship_city,
        "ship_state": inv.ship_state,
        "ship_zipcode": inv.ship_zipcode,
        "ship_country": inv.ship_country,
        "ship_boxes": inv.ship_boxes,
        "ship_weight": inv.ship_weight,
        "ship_account": inv.ship_account,
        "customer_account_id": inv.customer_account_id or "",
        "ship_qty": int(ship_qty or 0),
        "private_memo": inv.private_memo,
        "open_memo": inv.open_memo,
        "line_items": line_items,
        "line_item_count": len(line_items),
    }
