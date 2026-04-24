from __future__ import annotations

from typing import Any


def build_product_admin_row(style) -> dict[str, Any]:
    total_available = 0
    total_on_hand = 0
    for color in style.colors:
        for size in color.sizes:
            inv = size.inventory
            if inv:
                total_available += inv.qty_available or 0
                total_on_hand += inv.qty_on_hand or 0

    return {
        "id": style.id,
        "item_code": style.item_code,
        "item_name": style.item_name,
        "is_active": style.is_active,
        "category": style.web_category,
        "basic_price": float(style.basic_price) if style.basic_price else None,
        "pack_group": style.pack_group,
        "sum_of_pack": style.sum_of_pack,
        "color_count": len(style.colors),
        "inventory": {
            "qty_available": total_available,
            "qty_on_hand": total_on_hand,
            "in_stock": total_available > 0,
        },
        "last_synced": style.last_gsa_sync_at.isoformat() if style.last_gsa_sync_at else None,
        "updated_at": style.updated_at.isoformat() if style.updated_at else None,
    }
