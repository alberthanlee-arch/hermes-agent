from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
Path('/srv/dna-erp/app/assemblers/sales_order.py').write_text(Path('/tmp/tmp_sales_order_assembler.py').read_text())
Path('/srv/dna-erp/tests/test_ajapp_sales_order_assembler.py').write_text(Path('/tmp/tmp_sales_order_test.py').read_text())

list_path = Path('/srv/dna-erp/app/routes/ajapp_proxy_sales_orders_list.py')
text = list_path.read_text()
old_block = '''    def _derive_invoice_truth(inv_total: float, total_amount: float):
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

    def _derive_fulfillment(workflow: str, inv_total: float, total_amount: float):
        if workflow == "voided":
            return "voided", "Voided"
        truth_state, _ = _derive_invoice_truth(inv_total, total_amount)
        if truth_state == "overbilled":
            return "mismatch", "Invoice Mismatch"
        if truth_state == "invoiced":
            return "full", "Invoiced"
        if truth_state == "partial":
            return "partial", "Partial Invoice"
        if workflow == "pending":
            return "draft", "Draft"
        return "pending", "Pending"

    def _derive_status(workflow: str, inv_total: float, total_amount: float):
        if workflow == "voided":
            return "voided"
        truth_state, _ = _derive_invoice_truth(inv_total, total_amount)
        if truth_state == "overbilled":
            return "invoice_mismatch"
        if truth_state == "invoiced":
            return "invoiced"
        if truth_state == "partial":
            return "partial"
        if workflow == "pending":
            return "draft"
        return "open"

    items = []
    for r in page_rows:
        # SO-level ship_to_* is almost always NULL in our data — fall back to
        # customer's default address row for the "faint 3-line address" block.
        addr = addr_by_cust.get(r["customer_account_id"], {})
        ship_addr1 = r["ship_to_address1"] or addr.get("address1")
        ship_city = r["ship_to_city"] or addr.get("city")
        ship_state = r["ship_to_state"] or addr.get("state")
        ship_zip = r["ship_to_postal_code"] or addr.get("postal_code")
        address_line_1 = ship_addr1 or None
        city_line = _assemble_addr([ship_city, ship_state])
        if city_line and ship_zip:
            city_line = f"{city_line} {ship_zip}"
        elif ship_zip and not city_line:
            city_line = ship_zip

        contact = contact_by_cust.get(r["customer_account_id"], {}) or {}

        inv_total = float(r["inv_total"] or 0)
        total_amount = float(r["total_amount"] or 0)
        truth_state, overage_amount = _derive_invoice_truth(inv_total, total_amount)
        ff, ff_label = _derive_fulfillment(r["workflow_status"], inv_total, total_amount)
        status = _derive_status(r["workflow_status"], inv_total, total_amount)

        _po = (r["customer_po"] or "").strip()
        if _po == ".":
            _po = ""

        items.append({
            "id": r["id"],
            "so_number": r["so_number"],
            "external_gsa_order_id": r["external_gsa_order_id"],
            "orderDate": _fmt_date(r["order_date"]),
            "shipDate": _fmt_date(r["ship_date"]),
            "cancelDate": _fmt_date(r["cancel_date"]) if r["workflow_status"] == "voided" else None,
            "company": r["company_name"],
            "address": {
                "line1": address_line_1,
                "line2": city_line,
            },
            "poNumber": _po or None,
            "salesType": r["status"] or None,
            "contact": contact.get("name"),
            "phone": contact.get("phone"),
            "amount": total_amount,
            "qty": int(r["total_units"] or 0),
            "status": status,
            "fulfillment": ff,
            "statusLabel": ff_label,
            "invoicedAmount": inv_total,
            "invoiceTruthState": truth_state,
            "invoiceOverageAmount": round(overage_amount, 2) if overage_amount else 0.0,
        })
'''
new_block = '''    from app.assemblers.sales_order import build_sales_order_list_item

    items = []
    for r in page_rows:
        items.append(
            build_sales_order_list_item(
                r,
                default_addr=addr_by_cust.get(r["customer_account_id"], {}),
                contact=contact_by_cust.get(r["customer_account_id"], {}) or {},
                fmt_date=_fmt_date,
                assemble_addr=_assemble_addr,
            )
        )
'''
if old_block not in text:
    raise SystemExit('sales orders list block not found')
list_path.write_text(text.replace(old_block, new_block))

proxy_path = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
proxy_text = proxy_path.read_text()
old_detail = '''    # AJL-654 / Lisa follow-up: respect model-level linked invoice hydration and
    # compute canonical state from the hydrated invoice set instead of forcing a
    # brittle external_gsa_order_id::text join. Some invoices only carry the PO
    # number / so_reference string, not the numeric order id.
    detail = order.to_detail_dict()
    try:
        linked = detail.get("linked_invoices") or []
        inv_total = 0.0
        for inv in linked:
            try:
                inv_total += float(inv.get("matched_amount") or inv.get("grand_total") or 0)
            except Exception:
                pass
        detail["invoice_total"] = inv_total
        line_total = 0.0
        for line in detail.get("lines") or []:
            try:
                line_total += float(line.get("line_total") or 0)
            except Exception:
                pass
        total = max(float(order.total_amount or 0), line_total)
        detail["effective_total"] = total
        overage_amount = max(0.0, inv_total - total)
        if total <= 0:
            detail["invoice_truth_state"] = "unknown"
        elif overage_amount > 0.01:
            detail["invoice_truth_state"] = "overbilled"
        elif inv_total + 0.01 >= total:
            detail["invoice_truth_state"] = "invoiced"
        elif inv_total > 0:
            detail["invoice_truth_state"] = "partial"
        else:
            detail["invoice_truth_state"] = "pending"
        detail["invoice_overage_amount"] = round(overage_amount, 2)
        ws = (order.workflow_status or "").lower()
        if ws in ("voided", "void", "cancelled"):
            detail["state"] = "voided"
        elif inv_total <= 0 or total <= 0:
            detail["state"] = "pending" if ws != "draft" else "draft"
        elif inv_total + 0.01 >= total:
            detail["state"] = "invoiced"
        else:
            detail["state"] = "partial"
    except Exception:
        detail.setdefault("invoice_total", 0.0)
        detail.setdefault("linked_invoices", [])
        detail.setdefault("state", "pending")
    return jsonify({"ok": True, "order": detail})
'''
new_detail = '''    from app.assemblers.sales_order import augment_sales_order_detail_state

    detail = order.to_detail_dict()
    try:
        detail = augment_sales_order_detail_state(
            detail,
            workflow_status=order.workflow_status,
            total_amount=order.total_amount,
        )
    except Exception:
        detail.setdefault("invoice_total", 0.0)
        detail.setdefault("linked_invoices", [])
        detail.setdefault("state", "pending")
    return jsonify({"ok": True, "order": detail})
'''
if old_detail not in proxy_text:
    raise SystemExit('sales order detail block not found')
proxy_path.write_text(proxy_text.replace(old_detail, new_detail))
