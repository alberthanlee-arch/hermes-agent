from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
Path('/srv/dna-erp/app/assemblers/invoice.py').write_text(Path('/tmp/tmp_invoice_assembler.py').read_text())
Path('/srv/dna-erp/tests/test_ajapp_invoice_assembler.py').write_text(Path('/tmp/tmp_invoice_test.py').read_text())

invoices_path = Path('/srv/dna-erp/app/routes/invoices.py')
text = invoices_path.read_text()
text = text.replace('''def _serialize_invoice_summary(inv):\n    return {\n        "id": inv.id,\n        "invoice_number": inv.invoice_number,\n        "customer_name": inv.customer_name,\n        "external_gsa_customer_id": inv.external_gsa_customer_id,\n        "customer_account_id": inv.customer_account_id,\n        "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,\n        "due_date": inv.due_date.isoformat() if inv.due_date else None,\n        "po_number": inv.po_number,\n        "so_reference": inv.so_reference,\n        "grand_total": str(inv.grand_total) if inv.grand_total else "0.00",\n        "paid_amount": str(inv.paid_amount) if inv.paid_amount else "0.00",\n        "balance": str(inv.balance) if inv.balance else "0.00",\n        "payment_status": inv.payment_status,\n        "workflow_status": inv.workflow_status,\n        "last_seen_in_gsa_at": (\n            inv.last_seen_in_gsa_at.isoformat() if inv.last_seen_in_gsa_at else None\n        ),\n        "missing_upstream_count": inv.missing_upstream_count,\n        "last_synced_at": inv.last_synced_at.isoformat() if inv.last_synced_at else None,\n    }\n\n\n''', '''from app.assemblers.invoice import build_staff_invoice_detail, build_staff_invoice_summary\n\n\ndef _serialize_invoice_summary(inv):\n    return build_staff_invoice_summary(inv)\n\n\n''')
text = text.replace('''def _serialize_invoice_detail(inv):\n    result = _serialize_invoice_summary(inv)\n    result.update({\n        "ship_date": inv.ship_date.isoformat() if inv.ship_date else None,\n        "discount_amount": str(inv.discount_amount) if inv.discount_amount else "0.00",\n        "ship_amount": str(inv.ship_amount) if inv.ship_amount else "0.00",\n        "ship_method": inv.ship_method,\n        "ship_address1": inv.ship_address1,\n        "ship_address2": inv.ship_address2,\n        "ship_city": inv.ship_city,\n        "ship_state": inv.ship_state,\n        "ship_zipcode": inv.ship_zipcode,\n        "ship_country": inv.ship_country,\n        "ship_account": inv.ship_account,\n        "tracking_no": inv.tracking_no,\n        "terms": inv.terms,\n        "payment_type": inv.payment_type,\n        "sales_type": inv.sales_type,\n        "tier_level": inv.tier_level,\n        "private_memo": inv.private_memo,\n        "open_memo": inv.open_memo,\n        "line_items": [\n            {\n                "id": li.id,\n                "item_code": li.item_code,\n                "color": li.color,\n                "description": li.description,\n                "breakdown": li.breakdown,\n                "quantity": li.quantity,\n                "unit_price": str(li.unit_price) if li.unit_price else "0.00",\n                "line_amount": str(li.line_amount) if li.line_amount else "0.00",\n                "so_reference": li.so_reference,\n            }\n            for li in inv.line_items\n        ],\n    })\n    return result\n\n\n''', '''def _serialize_invoice_detail(inv):\n    return build_staff_invoice_detail(inv)\n\n\n''')
invoices_path.write_text(text)

proxy_path = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
proxy_text = proxy_path.read_text()
old = '''@ajapp_proxy_bp.route("/invoices/<invoice_id>", methods=["GET"])
def proxy_invoice_detail(invoice_id):
    """Get single invoice detail with line items."""
    from app.models.invoice import Invoice
    from app import db as _db

    inv = _db.session.get(Invoice, invoice_id)
    if not inv:
        inv = Invoice.query.filter_by(invoice_number=invoice_id).first()
    if not inv:
        return jsonify({"ok": False, "error": "Invoice not found"}), 404

    line_items = [{
        "id": li.id,
        "item_code": li.item_code,
        "color": li.color,
        "description": li.description,
        "breakdown": li.breakdown,
        "quantity": li.quantity,
        "unit_price": float(li.unit_price or 0),
        "line_amount": float(li.line_amount or 0),
        "so_reference": li.so_reference,
    } for li in inv.line_items]

    return jsonify({
        "ok": True,
        "invoice": {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "customer_name": inv.customer_name,
            "external_gsa_customer_id": inv.external_gsa_customer_id,
            "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,
            "due_date": inv.due_date.isoformat() if inv.due_date else None,
            "ship_date": inv.ship_date.isoformat() if inv.ship_date else None,
            "po_number": inv.po_number,
            "so_reference": inv.so_reference,
            "grand_total": float(inv.grand_total or 0),
            "paid_amount": float(inv.paid_amount or 0),
            "balance": float(inv.balance or 0),
            "discount_amount": float(inv.discount_amount or 0),
            "ship_amount": float(inv.ship_amount or 0),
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
            # AJL-547:detail-ship-enrich-begin
            "ship_account": inv.ship_account,
            "customer_account_id": inv.customer_account_id or "",
            "ship_qty": _ajl547_inv_qty(inv.id, _db),
            # AJL-547:detail-ship-enrich-end
            "private_memo": inv.private_memo,
            "open_memo": inv.open_memo,
            "line_items": line_items,
            "line_item_count": len(line_items),
        },
    })
'''
new = '''@ajapp_proxy_bp.route("/invoices/<invoice_id>", methods=["GET"])
def proxy_invoice_detail(invoice_id):
    """Get single invoice detail with line items."""
    from app.assemblers.invoice import build_ajapp_invoice_detail
    from app.models.invoice import Invoice
    from app import db as _db

    inv = _db.session.get(Invoice, invoice_id)
    if not inv:
        inv = Invoice.query.filter_by(invoice_number=invoice_id).first()
    if not inv:
        return jsonify({"ok": False, "error": "Invoice not found"}), 404

    return jsonify({
        "ok": True,
        "invoice": build_ajapp_invoice_detail(inv, ship_qty=_ajl547_inv_qty(inv.id, _db)),
    })
'''
if old not in proxy_text:
    raise SystemExit('invoice detail block not found')
proxy_path.write_text(proxy_text.replace(old, new))
