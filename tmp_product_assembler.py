from __future__ import annotations

from typing import Any, Iterable

from app.gsa.client import get_product_detail


class ProductNotFoundError(Exception):
    """Raised when a requested AJ App product cannot be resolved."""


def _safe_float(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _build_color_payload(color) -> tuple[dict[str, Any], int, int]:
    sizes = []
    color_avail = 0
    color_hand = 0
    for size in sorted(getattr(color, "sizes", []) or [], key=lambda x: getattr(x, "sort_order", 0) or 0):
        inventory = getattr(size, "inventory", None)
        qty_available = getattr(inventory, "qty_available", 0) if inventory else 0
        qty_on_hand = getattr(inventory, "qty_on_hand", 0) if inventory else 0
        color_avail += qty_available or 0
        color_hand += qty_on_hand or 0
        sizes.append({
            "size_code": getattr(size, "size_code", None),
            "size_name": getattr(size, "size_name", None),
            "sku": getattr(size, "sku", None),
            "barcode": getattr(size, "barcode", None),
            "pack_qty": getattr(size, "pack_qty", None),
            "qty_available": qty_available or 0,
            "qty_on_hand": qty_on_hand or 0,
        })
    payload = {
        "color_code": getattr(color, "color_code", None),
        "color_name": getattr(color, "color_name", None),
        "image_path": getattr(color, "image_path", None),
        "is_active": getattr(color, "is_active", None),
        "qty_available": color_avail,
        "qty_on_hand": color_hand,
        "sizes": sizes,
    }
    return payload, color_avail, color_hand


def _extract_upstream_product(item_code: str, product_detail_fetcher) -> dict[str, Any]:
    try:
        upstream = product_detail_fetcher(item_code)
    except Exception:
        return {}
    upstream_data = upstream.get("data") or {}
    upstream_products = upstream_data.get("products") or []
    if not upstream_products:
        return {}
    first = upstream_products[0] or {}
    return first if isinstance(first, dict) else {}


def _build_tier_prices(style, item_code: str, product_detail_fetcher, tier_levels: Iterable[int]) -> list[dict[str, Any]]:
    local_tiers = [
        {"tier_level": tp.tier_level, "price": float(tp.price)}
        for tp in sorted(getattr(style, "tier_prices", []) or [], key=lambda x: x.tier_level)
    ]
    if local_tiers:
        return local_tiers

    tier_prices = []
    for tier_level in tier_levels:
        try:
            upstream = product_detail_fetcher(item_code, tier_id=tier_level)
        except Exception:
            continue
        upstream_data = upstream.get("data") or {}
        upstream_products = upstream_data.get("products") or []
        if not upstream_products:
            continue
        first = upstream_products[0] or {}
        price = first.get("BasicPrice") or first.get("Price")
        numeric = _safe_float(price)
        if numeric is None:
            continue
        tier_prices.append({"tier_level": tier_level, "price": numeric})
    return tier_prices


def build_product_detail_contract(style, *, product_detail_fetcher=get_product_detail, tier_levels=(1, 2, 3, 4, 5)) -> dict[str, Any]:
    colors = []
    total_avail = 0
    total_hand = 0
    for color in sorted(getattr(style, "colors", []) or [], key=lambda x: getattr(x, "sort_order", 0) or 0):
        color_payload, color_avail, color_hand = _build_color_payload(color)
        total_avail += color_avail
        total_hand += color_hand
        colors.append(color_payload)

    images = [
        {
            "image_url": getattr(image, "image_url", None),
            "image_type": getattr(image, "image_type", None),
            "color_code": getattr(image, "color_code", None),
        }
        for image in sorted(getattr(style, "images", []) or [], key=lambda x: getattr(x, "sort_order", 0) or 0)
    ]

    upstream_first = _extract_upstream_product(getattr(style, "item_code"), product_detail_fetcher)
    tier_prices = _build_tier_prices(style, getattr(style, "item_code"), product_detail_fetcher, tier_levels)
    fabric_type = getattr(style, "fabric_type", None)
    last_synced = getattr(style, "last_gsa_sync_at", None)

    return {
        "id": getattr(style, "id", None),
        "item_code": getattr(style, "item_code", None),
        "item_name": getattr(style, "item_name", None),
        "fabric_number": getattr(style, "fabric_number", None) or getattr(style, "item_code", None),
        "fabric_type_id": getattr(style, "fabric_type_id", None),
        "fabric_type_code": getattr(fabric_type, "code", None) if fabric_type else None,
        "fabric_type_name": getattr(fabric_type, "name", None) if fabric_type else None,
        "fabric_type": getattr(fabric_type, "code", None) if fabric_type else None,
        "fabric_type_source": "fabric_type_designation" if fabric_type else None,
        "description": getattr(style, "description", None),
        "category": getattr(style, "web_category", None),
        "basic_price": _safe_float(getattr(style, "basic_price", None)),
        "pack_group": getattr(style, "pack_group", None),
        "sum_of_pack": getattr(style, "sum_of_pack", None),
        "is_active": getattr(style, "is_active", None),
        "is_new_arrival": getattr(style, "is_new_arrival", None),
        "image_path": getattr(style, "image_path", None),
        "gsa_item_id": getattr(style, "external_gsa_item_id", None),
        "fabric_content": upstream_first.get("FabricContent") or None,
        "country_of_origin": upstream_first.get("COO") or None,
        "qty_available": total_avail,
        "qty_on_hand": total_hand,
        "in_stock": total_avail > 0,
        "color_count": len(colors),
        "colors": colors,
        "images": images,
        "tier_prices": tier_prices,
        "last_synced": last_synced.isoformat() if last_synced else None,
    }


def assemble_product_detail(product_id: str, *, product_detail_fetcher=get_product_detail) -> dict[str, Any]:
    from app.models.product import Style

    style = Style.query.get(product_id)
    if not style:
        style = Style.query.filter_by(item_code=product_id).first()
    if not style:
        raise ProductNotFoundError("Product not found")
    return build_product_detail_contract(style, product_detail_fetcher=product_detail_fetcher)
