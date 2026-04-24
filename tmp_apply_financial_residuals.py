from pathlib import Path

Path('/srv/dna-erp/tests/test_financial_freshness_assembler.py').write_text(Path('/tmp/tmp_financial_freshness_test.py').read_text())
Path('/srv/dna-erp/app/assemblers/financial.py').write_text(Path('/tmp/tmp_financial_assembler.py').read_text())

payments = Path('/srv/dna-erp/app/routes/payments.py')
pt = payments.read_text()
pt = pt.replace('from app.sync.payment_sync import reconcile_payments, reconcile_credit_memos, reconcile_deposits\n', '')
if '@payments_bp.route("/admin/deposits/<deposit_id>", methods=["GET"])' not in pt:
    marker = '@payments_bp.route("/admin/deposits/sync", methods=["POST"])\n'
    insert = '''@payments_bp.route("/admin/deposits/<deposit_id>", methods=["GET"])
@permission_required("payments:read")
def get_deposit_admin(deposit_id):
    from app.assemblers.financial import build_deposit_detail
    deposit = CustomerDeposit.query.get(deposit_id)
    if not deposit:
        deposit = CustomerDeposit.query.filter_by(deposit_number=deposit_id).first()
    if not deposit:
        return jsonify({"error": "Deposit not found"}), 404
    return jsonify(build_deposit_detail(deposit))


''' + marker
    pt = pt.replace(marker, insert)
payments.write_text(pt)

proxy = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
ptext = proxy.read_text()
ptext = ptext.replace('''    rows = []
    for p in payments:
        rows.append({
            "id": p.id,
            "external_gsa_payment_id": p.external_gsa_payment_id,
            "check_number": p.check_number,
            "payment_type": p.payment_type,
            "payment_date": p.payment_date.isoformat() if p.payment_date else None,
            "payment_amount": float(p.payment_amount) if p.payment_amount else 0.0,
            "credit_amount": float(p.credit_amount) if p.credit_amount else 0.0,
            "actual_paid": float(p.actual_paid) if p.actual_paid else 0.0,
            "invoice_amount": float(p.invoice_amount) if p.invoice_amount else 0.0,
            "invoice_number": p.invoice_number,
            "customer_name": p.customer_name,
            "memo": p.memo,
            "sync_source": p.sync_source,
            "last_synced_at": p.last_synced_at.isoformat() if p.last_synced_at else None,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        })

    days_behind = None
    note = 'No local payment sync timestamps found yet.'
    stale_likely = True
    if max_payment_date:
        days_behind = (date.today() - max_payment_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Local AJ App payments only run through {max_payment_date.isoformat()}; this surface may be stale until payment sync catches up.'
        else:
            note = f'Local AJ App payments are populated through {max_payment_date.isoformat()}.'

    return jsonify({
        "ok": True,
        "payments": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": {
            "source": "local-payment-sync",
            "local_total_payments": freshness_total,
            "max_payment_date": max_payment_date.isoformat() if max_payment_date else None,
            "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
            "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
            "local_days_behind": days_behind,
            "stale_likely": stale_likely,
            "note": note,
        },
    })
''', '''    from app.assemblers.financial import build_payment_row, build_payment_list_freshness
    rows = [build_payment_row(p) for p in payments]

    return jsonify({
        "ok": True,
        "payments": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": build_payment_list_freshness(
            total_count=freshness_total,
            max_payment_date=max_payment_date,
            max_last_synced_at=max_last_synced_at,
            max_created_at=max_created_at,
        ),
    })
''')
ptext = ptext.replace('''    result = payment.to_dict()
    result["applications"] = [a.to_dict() for a in getattr(payment, "applications", [])]
    result["credit_memo_applications"] = [a.to_dict() for a in getattr(payment, "credit_memo_applications", [])]
    result["applications"] = [a.to_dict() for a in payment.applications]
    result["external_gsa_customer_id"] = payment.external_gsa_customer_id

    days_behind = None
    stale_likely = True
    note = 'No local payment sync timestamps found yet.'
    if payment.payment_date:
        days_behind = (date.today() - payment.payment_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Payment detail comes from local AJ App sync through {payment.payment_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Payment detail is populated through {payment.payment_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-payment-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("last_synced_at"),
    }
    return jsonify(result)
''', '''    from app.assemblers.financial import build_payment_detail
    return jsonify(build_payment_detail(payment))
''')
ptext = ptext.replace('''    rows = [m.to_dict() for m in memos]

    days_behind = None
    note = 'No local credit memo sync timestamps found yet.'
    stale_likely = True
    if max_issue_date:
        days_behind = (date.today() - max_issue_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Local AJ App credit memos only run through {max_issue_date.isoformat()}; verify sync freshness before treating this as current.'
        else:
            note = f'Local AJ App credit memos are populated through {max_issue_date.isoformat()}.'

    return jsonify({
        "ok": True,
        "credit_memos": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": {
            "source": "local-credit-memo-sync",
            "local_total_credit_memos": freshness_total,
            "max_issue_date": max_issue_date.isoformat() if max_issue_date else None,
            "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
            "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
            "local_days_behind": days_behind,
            "stale_likely": stale_likely,
            "note": note,
        },
    })
''', '''    from app.assemblers.financial import build_credit_memo_row, build_credit_memo_list_freshness
    rows = [build_credit_memo_row(m) for m in memos]

    return jsonify({
        "ok": True,
        "credit_memos": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": build_credit_memo_list_freshness(
            total_count=freshness_total,
            max_issue_date=max_issue_date,
            max_last_synced_at=max_last_synced_at,
            max_created_at=max_created_at,
        ),
    })
''')
ptext = ptext.replace('''    result = memo.to_dict()
    result["applications"] = [a.to_dict() for a in getattr(memo, "applications", [])]
    days_behind = None
    stale_likely = True
    note = 'No local credit memo sync timestamps found yet.'
    if memo.issue_date:
        days_behind = (date.today() - memo.issue_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Credit memo detail comes from local AJ App sync through {memo.issue_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Credit memo detail is populated through {memo.issue_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-credit-memo-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("last_synced_at"),
    }
    return jsonify(result)
''', '''    from app.assemblers.financial import build_credit_memo_detail
    return jsonify(build_credit_memo_detail(memo))
''')
ptext = ptext.replace('''    def _status(dep):
        amount = Decimal(dep.deposit_amount or 0)
        applied = Decimal(dep.applied_amount or 0)
        balance = Decimal(dep.balance or 0)
        if balance <= 0 and applied > 0:
            return "fully_applied"
        if applied > 0:
            return "partially_applied"
        return "held"

    def _serialize(dep):
        return {
            "id": dep.id,
            "external_gsa_deposit_id": dep.external_gsa_deposit_id,
            "customer_name": dep.customer_name,
            "deposit_date": dep.deposit_date.isoformat() if dep.deposit_date else None,
            "deposit_amount": float(dep.deposit_amount) if dep.deposit_amount else 0.0,
            "applied_amount": float(dep.applied_amount) if dep.applied_amount else 0.0,
            "balance": float(dep.balance) if dep.balance else 0.0,
            "payment_type": dep.payment_type,
            "applied_to_order": dep.applied_to_order,
            "reference_number": dep.memo or "",
            "status": _status(dep),
            "last_synced_at": dep.last_synced_at.isoformat() if dep.last_synced_at else None,
            "created_at": dep.created_at.isoformat() if dep.created_at else None,
        }
''', '    from app.assemblers.financial import build_deposit_row, build_deposit_detail, build_deposit_list_freshness\n')
ptext = ptext.replace('''    deposits = CustomerDeposit.query.order_by(CustomerDeposit.deposit_date.desc(), CustomerDeposit.created_at.desc()).all()
    rows = [_serialize(d) for d in deposits]
''', '    deposits = CustomerDeposit.query.order_by(CustomerDeposit.deposit_date.desc(), CustomerDeposit.created_at.desc()).all()\n    rows = [build_deposit_row(d) for d in deposits]\n')
ptext = ptext.replace('''    days_behind = None
    stale_likely = True
    note = 'No local deposit sync timestamps found yet.'
    if max_deposit_date:
        days_behind = (date.today() - max_deposit_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Local AJ App deposits only run through {max_deposit_date.isoformat()}; verify sync freshness before treating this as current.'
        else:
            note = f'Local AJ App deposits are populated through {max_deposit_date.isoformat()}.'

    # === AJL-489 deposit note override BEGIN ===
    # When sync has demonstrably run but the deposits table is still empty,
    # promote the placeholder note to the truthful one. Runs after
    # max_deposit_date is assigned from the freshness query.
    if last_sync_run_at and not max_deposit_date:
        _source_rows = None
        try:
            if isinstance(last_sync_detail, dict):
                _source_rows = last_sync_detail.get("source_rows")
        except Exception:
            _source_rows = None
        if _source_rows == 0:
            note = (
                f"Deposit sync last ran at {last_sync_run_at}; GSA "
                "DepositReport returned 0 held deposits."
            )
        else:
            note = (
                f"Deposit sync last ran at {last_sync_run_at}; "
                "no deposit rows persisted locally yet."
            )
    # === AJL-489 deposit note override END ===

    return jsonify({
        "ok": True,
        "deposits": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": {
            "source": "local-deposit-sync",
            "local_total_deposits": freshness_total,
            "max_deposit_date": max_deposit_date.isoformat() if max_deposit_date else None,
            "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
            "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
            "local_days_behind": days_behind,
            "stale_likely": stale_likely,
            "note": note,
            # AJL-489-freshness-extra-start
            "last_sync_run_at": last_sync_run_at,
            "last_sync_detail": last_sync_detail,
            # AJL-489-freshness-extra-end
        },
    })
''', '''    return jsonify({
        "ok": True,
        "deposits": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": build_deposit_list_freshness(
            total_count=freshness_total,
            max_deposit_date=max_deposit_date,
            max_last_synced_at=max_last_synced_at,
            max_created_at=max_created_at,
            last_sync_run_at=last_sync_run_at,
            last_sync_detail=last_sync_detail,
        ),
    })
''')
ptext = ptext.replace('''    result = {
        "id": deposit.id,
        "external_gsa_deposit_id": deposit.external_gsa_deposit_id,
        "customer_name": deposit.customer_name,
        "deposit_date": deposit.deposit_date.isoformat() if deposit.deposit_date else None,
        "deposit_amount": float(deposit.deposit_amount) if deposit.deposit_amount else 0.0,
        "applied_amount": float(deposit.applied_amount) if deposit.applied_amount else 0.0,
        "balance": float(deposit.balance) if deposit.balance else 0.0,
        "payment_type": deposit.payment_type,
        "applied_to_order": deposit.applied_to_order,
        "reference_number": deposit.memo or "",
        "status": _status(deposit),
        "last_synced_at": deposit.last_synced_at.isoformat() if deposit.last_synced_at else None,
        "created_at": deposit.created_at.isoformat() if deposit.created_at else None,
    }
    days_behind = None
    stale_likely = True
    note = 'No local deposit sync timestamps found yet.'
    if deposit.deposit_date:
        days_behind = (date.today() - deposit.deposit_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Deposit detail comes from local AJ App sync through {deposit.deposit_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Deposit detail is populated through {deposit.deposit_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-deposit-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("last_synced_at"),
    }
    return jsonify(result)
''', '''    return jsonify(build_deposit_detail(deposit))
''')
proxy.write_text(ptext)
