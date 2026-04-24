from pathlib import Path

Path('/srv/dna-erp/tests/test_financial_assembler.py').write_text(Path('/tmp/tmp_financial_assembler_test.py').read_text())
Path('/srv/dna-erp/tests/test_po_gateway.py').write_text(Path('/tmp/tmp_po_gateway_test.py').read_text())
Path('/srv/dna-erp/app/assemblers/financial.py').write_text(Path('/tmp/tmp_financial_assembler.py').read_text())

gw = Path('/srv/dna-erp/app/gsa/gateway.py')
text = gw.read_text()
if 'def update_purchase_order_status_in_gsa(' not in text:
    marker = 'def create_purchase_order_in_gsa(payload):\n'
    insert = '''def update_purchase_order_status_in_gsa(po, requested_status: str, *, now_factory=None, commit_fn=None):\n    from app.gsa.web_session import save_purchase_order_status\n    requested = str(requested_status or '').strip().lower()\n    action_map = {\n        'open': ('open', 'open'),\n        'active': ('open', 'open'),\n        'reopen': ('open', 'open'),\n        'closed': ('close', 'closed'),\n        'close': ('close', 'closed'),\n        'void': ('void', 'voided'),\n        'voided': ('void', 'voided'),\n    }\n    mapped = action_map.get(requested)\n    if not mapped:\n        raise GatewayError(f'Unsupported status: {requested_status}')\n    upstream_action, local_status = mapped\n    if not getattr(po, 'external_gsa_po_id', None):\n        raise GatewayError('PO is missing external_gsa_po_id; cannot change live GSA status')\n    result = save_purchase_order_status(po.external_gsa_po_id, upstream_action)\n    from datetime import datetime, timezone\n    now = now_factory() if now_factory else datetime.now(timezone.utc)\n    po.status = local_status\n    po.last_synced_at = now\n    if commit_fn:\n        commit_fn()\n    else:\n        db.session.commit()\n    return {\n        'ok': True,\n        'action': upstream_action,\n        'status': local_status,\n        'purchase_order': po.to_detail_dict(),\n        'gsa': result,\n    }\n\n\n''' + marker
    text = text.replace(marker, insert)

gw.write_text(text)

proxy = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
ptext = proxy.read_text()
old_po = '''    from app.models.purchasing import PurchaseOrder
    from app import db as _db
    from app.gsa.web_session import save_purchase_order_status
    from app.routes.ajapp_proxy_purchase_create import _authenticate_aj_request, _user_has_permission
'''
new_po = '''    from app.models.purchasing import PurchaseOrder
    from app import db as _db
    from app.gsa.gateway import GatewayError, update_purchase_order_status_in_gsa
    from app.routes.ajapp_proxy_purchase_create import _authenticate_aj_request, _user_has_permission
'''
ptext = ptext.replace(old_po, new_po)
old_body = '''    payload = request.get_json(force=True, silent=True) or {}
    requested = str(payload.get("status") or payload.get("action") or "").strip().lower()
    action_map = {
        "open": ("open", "open"),
        "active": ("open", "open"),
        "reopen": ("open", "open"),
        "closed": ("close", "closed"),
        "close": ("close", "closed"),
        "void": ("void", "voided"),
        "voided": ("void", "voided"),
    }
    mapped = action_map.get(requested)
    if not mapped:
        return jsonify({"ok": False, "error": "Unsupported status", "supported": sorted(action_map)}), 400
    upstream_action, local_status = mapped

'''
ptext = ptext.replace(old_body, '    payload = request.get_json(force=True, silent=True) or {}\n    requested = str(payload.get("status") or payload.get("action") or "").strip().lower()\n\n')
old_try = '''    if not po.external_gsa_po_id:
        return jsonify({"ok": False, "error": "PO is missing external_gsa_po_id; cannot change live GSA status"}), 409

    try:
        result = save_purchase_order_status(po.external_gsa_po_id, upstream_action)
    except Exception as exc:
        logger.exception("PO status update failed for %s", po.external_gsa_po_id)
        return jsonify({"ok": False, "error": str(exc)}), 502

    po.status = local_status
    po.last_synced_at = datetime.now(timezone.utc)
    _db.session.commit()

    return jsonify({
        "ok": True,
        "action": upstream_action,
        "status": local_status,
        "purchase_order": po.to_detail_dict(),
        "gsa": result,
    })
'''
new_try = '''    try:
        result = update_purchase_order_status_in_gsa(po, requested, commit_fn=_db.session.commit)
        return jsonify(result)
    except GatewayError as exc:
        status = 409 if 'missing external_gsa_po_id' in str(exc).lower() else 400
        return jsonify({"ok": False, "error": str(exc)}), status
    except Exception as exc:
        logger.exception("PO status update failed for %s", getattr(po, 'external_gsa_po_id', None))
        return jsonify({"ok": False, "error": str(exc)}), 502
'''
ptext = ptext.replace(old_try, new_try)
proxy.write_text(ptext)

payments = Path('/srv/dna-erp/app/routes/payments.py')
pt = payments.read_text()
pt = pt.replace('return jsonify({\n        "payments": [p.to_dict() for p in paginated.items],\n', 'from app.assemblers.financial import build_payment_row\n    return jsonify({\n        "payments": [build_payment_row(p) for p in paginated.items],\n')
pt = pt.replace('''    result = payment.to_dict()
    result["applications"] = [a.to_dict() for a in payment.applications]
    return jsonify(result)
''', '''    from app.assemblers.financial import build_payment_detail
    return jsonify(build_payment_detail(payment))
''')
payments.write_text(pt)

credit = Path('/srv/dna-erp/app/routes/credit_memo_routes.py')
ct = credit.read_text()
ct = ct.replace('''def _serialize_memo(cm):
    result = {
        "id": cm.id,
        "memo_number": cm.memo_number,
        "credit_memo_number": cm.memo_number,
        "customer_id": cm.customer_id,
        "status": cm.status,
        "memo_date": cm.memo_date.isoformat() if cm.memo_date else None,
        "issue_date": cm.memo_date.isoformat() if cm.memo_date else None,
        "reason": cm.reason,
        "credit_type": cm.reason,
        "invoice_id": cm.invoice_id,
        "order_id": cm.order_id,
        "amount": float(cm.amount) if cm.amount is not None else 0.0,
        "amount_applied": float(cm.amount_applied) if cm.amount_applied is not None else 0.0,
        "amount_remaining": float(cm.amount_remaining) if cm.amount_remaining is not None else 0.0,
        "internal_notes": cm.internal_notes,
        "customer_notes": cm.customer_notes,
        "created_by": cm.created_by,
        "voided_by": cm.voided_by,
        "voided_at": cm.voided_at.isoformat() if cm.voided_at else None,
        "void_reason": cm.void_reason,
        "created_at": cm.created_at.isoformat() if cm.created_at else None,
        "updated_at": cm.updated_at.isoformat() if cm.updated_at else None,
    }
    try:
        result["customer_name"] = cm.customer.company_name if cm.customer else None
    except Exception:
        result["customer_name"] = None
    try:
        result["created_by_name"] = cm.creator.display_name if cm.creator else None
    except Exception:
        result["created_by_name"] = None
    return result
''', 'from app.assemblers.financial import build_credit_memo_row as _serialize_memo\n')
credit.write_text(ct)

dep = Path('/srv/dna-erp/app/routes/deposit_routes.py')
dt = dep.read_text()
dt = dt.replace('''def _serialize_deposit(dep):
    result = {
        "id": dep.id,
        "deposit_number": dep.deposit_number,
        "external_gsa_deposit_id": dep.deposit_number,
        "customer_id": dep.customer_id,
        "status": dep.status,
        "deposit_date": dep.deposit_date.isoformat() if dep.deposit_date else None,
        "payment_method": dep.payment_method,
        "payment_type": dep.payment_method,
        "reference_number": dep.reference_number,
        "amount": float(dep.amount) if dep.amount is not None else 0.0,
        "deposit_amount": float(dep.amount) if dep.amount is not None else 0.0,
        "amount_applied": float(dep.amount_applied) if dep.amount_applied is not None else 0.0,
        "applied_amount": float(dep.amount_applied) if dep.amount_applied is not None else 0.0,
        "amount_remaining": float(dep.amount_remaining) if dep.amount_remaining is not None else 0.0,
        "balance": float(dep.amount_remaining) if dep.amount_remaining is not None else 0.0,
        "order_id": dep.order_id,
        "applied_to_order": dep.order_id,
        "internal_notes": dep.internal_notes,
        "created_by": dep.created_by,
        "voided_by": dep.voided_by,
        "voided_at": dep.voided_at.isoformat() if dep.voided_at else None,
        "void_reason": dep.void_reason,
        "created_at": dep.created_at.isoformat() if dep.created_at else None,
        "updated_at": dep.updated_at.isoformat() if dep.updated_at else None,
    }
    try:
        result["customer_name"] = dep.customer.company_name if dep.customer else None
    except Exception:
        result["customer_name"] = None
    try:
        result["created_by_name"] = dep.creator.display_name if dep.creator else None
    except Exception:
        result["created_by_name"] = None
    return result
''', 'from app.assemblers.financial import build_deposit_row as _serialize_deposit\n')
dep.write_text(dt)
