from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any


def build_sync_freshness(*, source: str, anchor_date, last_synced_at=None, empty_note: str, stale_label: str, fresh_label: str):
    days_behind = None
    stale_likely = True
    note = empty_note
    if anchor_date:
        days_behind = (date.today() - anchor_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = stale_label.format(date=anchor_date.isoformat())
        else:
            note = fresh_label.format(date=anchor_date.isoformat())
    return {
        "source": source,
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": last_synced_at,
    }


def build_payment_row(payment):
    return payment.to_dict()


def build_payment_detail(payment):
    result = payment.to_dict()
    result["applications"] = [a.to_dict() for a in getattr(payment, "applications", [])]
    result["credit_memo_applications"] = [a.to_dict() for a in getattr(payment, "credit_memo_applications", [])]
    result["external_gsa_customer_id"] = payment.external_gsa_customer_id
    result["freshness"] = build_sync_freshness(
        source="local-payment-sync",
        anchor_date=payment.payment_date,
        last_synced_at=result.get("last_synced_at"),
        empty_note="No local payment sync timestamps found yet.",
        stale_label="Payment detail comes from local AJ App sync through {date}; verify freshness before treating it as current.",
        fresh_label="Payment detail is populated through {date} in local AJ App sync.",
    )
    return result


def build_credit_memo_row(memo):
    return memo.to_dict()


def build_credit_memo_detail(memo):
    result = memo.to_dict()
    result["applications"] = [a.to_dict() for a in getattr(memo, "applications", [])]
    anchor_date = getattr(memo, "issue_date", None) or getattr(memo, "memo_date", None)
    result["freshness"] = build_sync_freshness(
        source="local-credit-memo-sync",
        anchor_date=anchor_date,
        last_synced_at=result.get("last_synced_at"),
        empty_note="No local credit memo sync timestamps found yet.",
        stale_label="Credit memo detail comes from local AJ App sync through {date}; verify freshness before treating it as current.",
        fresh_label="Credit memo detail is populated through {date} in local AJ App sync.",
    )
    return result


def derive_deposit_status(dep):
    existing = getattr(dep, "status", None)
    if existing:
        return existing
    amount = Decimal(getattr(dep, "deposit_amount", None) or getattr(dep, "amount", 0) or 0)
    applied = Decimal(getattr(dep, "applied_amount", None) or getattr(dep, "amount_applied", 0) or 0)
    balance = Decimal(getattr(dep, "balance", None) or getattr(dep, "amount_remaining", 0) or 0)
    if balance <= 0 and applied > 0:
        return "fully_applied"
    if applied > 0:
        return "partially_applied"
    return "held"


def build_deposit_row(dep):
    if hasattr(dep, 'to_dict'):
        result = dep.to_dict()
    else:
        result = {
            "id": dep.id,
            "external_gsa_deposit_id": getattr(dep, 'external_gsa_deposit_id', None),
            "customer_name": getattr(dep, 'customer_name', None),
            "deposit_date": dep.deposit_date.isoformat() if getattr(dep, 'deposit_date', None) else None,
            "deposit_amount": float(getattr(dep, 'deposit_amount', 0) or 0),
            "applied_amount": float(getattr(dep, 'applied_amount', 0) or 0),
            "balance": float(getattr(dep, 'balance', 0) or 0),
            "payment_type": getattr(dep, 'payment_type', None),
            "applied_to_order": getattr(dep, 'applied_to_order', None),
            "reference_number": getattr(dep, 'memo', '') or '',
            "last_synced_at": dep.last_synced_at.isoformat() if getattr(dep, 'last_synced_at', None) else None,
            "created_at": dep.created_at.isoformat() if getattr(dep, 'created_at', None) else None,
        }
    result["status"] = derive_deposit_status(dep)
    return result


def build_deposit_detail(dep):
    result = build_deposit_row(dep)
    result["freshness"] = build_sync_freshness(
        source="local-deposit-sync",
        anchor_date=getattr(dep, 'deposit_date', None),
        last_synced_at=result.get("last_synced_at"),
        empty_note="No local deposit sync timestamps found yet.",
        stale_label="Deposit detail comes from local AJ App sync through {date}; verify freshness before treating it as current.",
        fresh_label="Deposit detail is populated through {date} in local AJ App sync.",
    )
    return result


def build_payment_list_freshness(*, total_count, max_payment_date, max_last_synced_at, max_created_at):
    data = build_sync_freshness(
        source="local-payment-sync",
        anchor_date=max_payment_date,
        last_synced_at=max_last_synced_at.isoformat() if max_last_synced_at else None,
        empty_note="No local payment sync timestamps found yet.",
        stale_label="Local AJ App payments only run through {date}; this surface may be stale until payment sync catches up.",
        fresh_label="Local AJ App payments are populated through {date}.",
    )
    data.update({
        "local_total_payments": total_count,
        "max_payment_date": max_payment_date.isoformat() if max_payment_date else None,
        "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
        "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
    })
    return data


def build_credit_memo_list_freshness(*, total_count, max_issue_date, max_last_synced_at, max_created_at):
    data = build_sync_freshness(
        source="local-credit-memo-sync",
        anchor_date=max_issue_date,
        last_synced_at=max_last_synced_at.isoformat() if max_last_synced_at else None,
        empty_note="No local credit memo sync timestamps found yet.",
        stale_label="Local AJ App credit memos only run through {date}; verify sync freshness before treating this as current.",
        fresh_label="Local AJ App credit memos are populated through {date}.",
    )
    data.update({
        "local_total_credit_memos": total_count,
        "max_issue_date": max_issue_date.isoformat() if max_issue_date else None,
        "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
        "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
    })
    return data


def build_deposit_list_freshness(*, total_count, max_deposit_date, max_last_synced_at, max_created_at, last_sync_run_at=None, last_sync_detail=None):
    data = build_sync_freshness(
        source="local-deposit-sync",
        anchor_date=max_deposit_date,
        last_synced_at=max_last_synced_at.isoformat() if max_last_synced_at else None,
        empty_note="No local deposit sync timestamps found yet.",
        stale_label="Local AJ App deposits only run through {date}; verify sync freshness before treating this as current.",
        fresh_label="Local AJ App deposits are populated through {date}.",
    )
    note = data['note']
    if last_sync_run_at and not max_deposit_date:
        source_rows = last_sync_detail.get('source_rows') if isinstance(last_sync_detail, dict) else None
        if source_rows == 0:
            note = f'Deposit sync last ran at {last_sync_run_at}; GSA DepositReport returned 0 held deposits.'
        else:
            note = f'Deposit sync last ran at {last_sync_run_at}; no deposit rows persisted locally yet.'
        data['note'] = note
    data.update({
        "local_total_deposits": total_count,
        "max_deposit_date": max_deposit_date.isoformat() if max_deposit_date else None,
        "max_last_synced_at": max_last_synced_at.isoformat() if max_last_synced_at else None,
        "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
        "last_sync_run_at": last_sync_run_at,
        "last_sync_detail": last_sync_detail,
    })
    return data
