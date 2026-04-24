from __future__ import annotations

from datetime import timezone
from typing import Any

_TIER_LABEL = {
    1241: "T1",
    1242: "T2",
    1243: "T3",
    1244: "T4",
    1245: "T5",
}


def assemble_customer_addr(addr_row: dict[str, Any] | None) -> str | None:
    if not addr_row:
        return None
    parts = []
    if addr_row.get("address1"):
        parts.append(addr_row["address1"])
    city = addr_row.get("city")
    state = addr_row.get("state")
    postal = addr_row.get("postal_code")
    tail = ", ".join([p for p in [city, state] if p])
    if tail and postal:
        tail = tail + " " + postal
    elif postal:
        tail = postal
    if tail:
        parts.append(tail)
    return ", ".join(parts) if parts else None


def build_customer_list_row(row, *, contact=None, addr_row=None, agg=None, last=None, now_ts=None):
    contact = contact or {}
    agg = agg or {}
    flag = None
    if row.get("customer_tier_level") in (1241, 1242):
        flag = "contract"
    created_at = row.get("created_at")
    if created_at and now_ts:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if (now_ts - created_at).days <= 30:
            flag = "new"

    gsa_id = row.get("external_gsa_customer_id")
    return {
        "id": gsa_id if gsa_id is not None else row.get("id"),
        "erpId": row.get("id"),
        "name": row.get("company_name") or row.get("dba_name") or "—",
        "addr": assemble_customer_addr(addr_row) or "—",
        "contact": contact.get("name") or "—",
        "phone": contact.get("phone") or "",
        "tier": _TIER_LABEL.get(row.get("customer_tier_level"), "—"),
        "lifetime": round(float(agg.get("lifetime", 0.0) or 0.0), 2),
        "ytd": round(float(agg.get("ytd", 0.0) or 0.0), 2),
        "lastOrder": last if last and last.get("id") else None,
        "flag": flag,
    }


def build_customer_gateway_truth(gw: dict[str, Any] | None, query: str) -> dict[str, Any]:
    gw = gw or {}
    items = gw.get("items") or gw.get("results") or []
    return {
        "source": "app.gsa.gateway.search_customers_resilient",
        "query": query,
        "count": len(items),
        "items": items,
    }


def build_cached_customer_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "n": row.get("n", ""),
        "cn": row.get("cn", ""),
        "ph": row.get("ph", ""),
        "ph2": row.get("ph2", ""),
        "em": row.get("em", ""),
        "ad": row.get("ad", ""),
        "city": row.get("city", ""),
        "state": row.get("state", ""),
        "url": row.get("url", ""),
    }


def build_customer_search_row(row: dict[str, Any], *, duplicate_count: int = 0) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "company_name": row.get("n", ""),
        "contact_name": row.get("cn", ""),
        "phone": row.get("ph", ""),
        "email": row.get("em", ""),
        "address": row.get("ad", ""),
        "city": row.get("city", ""),
        "state": row.get("state", ""),
        "gsa_url": row.get("url", ""),
        "is_duplicate_contact": duplicate_count >= 2,
        "duplicate_count": duplicate_count if duplicate_count >= 2 else 0,
    }
