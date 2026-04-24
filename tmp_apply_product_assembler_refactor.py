from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
Path('/srv/dna-erp/app/assemblers/__init__.py').write_text('"""AJ App canonical assembler modules."""\n')
Path('/srv/dna-erp/app/assemblers/product.py').write_text(Path('/tmp/tmp_product_assembler.py').read_text())

route_path = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
text = route_path.read_text()
old = '''@ajapp_proxy_bp.route("/products/<product_id>", methods=["GET"])
def proxy_product_detail(product_id):
    """Get product detail with colors, sizes, inventory from ERP DB."""
    from app.models.product import Style, StyleColor, StyleSize, InventorySnapshot, ProductImage, TierPrice
    from app import db as _db
    from app.gsa.client import get_product_detail

    style = Style.query.get(product_id)
    if not style:
        # Try by item_code
        style = Style.query.filter_by(item_code=product_id).first()
    if not style:
        return jsonify({"ok": False, "error": "Product not found"}), 404

    colors = []
    total_avail = 0
    total_hand = 0
    for c in sorted(style.colors, key=lambda x: x.sort_order or 0):
        sizes = []
        color_avail = 0
        color_hand = 0
        for sz in sorted(c.sizes, key=lambda x: x.sort_order or 0):
            inv = sz.inventory
            qa = inv.qty_available if inv else 0
            qh = inv.qty_on_hand if inv else 0
            color_avail += qa
            color_hand += qh
            sizes.append({
                "size_code": sz.size_code,
                "size_name": sz.size_name,
                "sku": sz.sku,
                "barcode": sz.barcode,
                "pack_qty": sz.pack_qty,
                "qty_available": qa,
                "qty_on_hand": qh,
            })
        total_avail += color_avail
        total_hand += color_hand
        colors.append({
            "color_code": c.color_code,
            "color_name": c.color_name,
            "image_path": c.image_path,
            "is_active": c.is_active,
            "qty_available": color_avail,
            "qty_on_hand": color_hand,
            "sizes": sizes,
        })

    images = [{
        "image_url": img.image_url,
        "image_type": img.image_type,
        "color_code": img.color_code,
    } for img in sorted(style.images, key=lambda x: x.sort_order or 0)]

    tier_prices = [{
        "tier_level": tp.tier_level,
        "price": float(tp.price),
    } for tp in sorted(style.tier_prices, key=lambda x: x.tier_level)]

    fabric_content = None
    country_of_origin = None
    try:
        upstream = get_product_detail(style.item_code)
        upstream_data = upstream.get("data") or {}
        upstream_products = upstream_data.get("products") or []
        if upstream_products:
            first = upstream_products[0] or {}
            fabric_content = first.get("FabricContent") or None
            country_of_origin = first.get("COO") or None
    except Exception:
        pass

    if not tier_prices:
        for tier_level in (1, 2, 3, 4, 5):
            try:
                upstream = get_product_detail(style.item_code, tier_id=tier_level)
                upstream_data = upstream.get("data") or {}
                upstream_products = upstream_data.get("products") or []
                if not upstream_products:
                    continue
                first = upstream_products[0] or {}
                price = first.get("BasicPrice") or first.get("Price")
                if price is None:
                    continue
                tier_prices.append({"tier_level": tier_level, "price": float(price)})
            except Exception:
                continue

    return jsonify({
        "ok": True,
        "product": {
            "id": style.id,
            "item_code": style.item_code,
            "item_name": style.item_name,
            "fabric_number": style.fabric_number or style.item_code,
            "fabric_type_id": style.fabric_type_id,
            "fabric_type_code": style.fabric_type.code if style.fabric_type else None,
            "fabric_type_name": style.fabric_type.name if style.fabric_type else None,
            "fabric_type": style.fabric_type.code if style.fabric_type else None,
            "fabric_type_source": "fabric_type_designation" if style.fabric_type else None,
            "description": style.description,
            "category": style.web_category,
            "basic_price": float(style.basic_price) if style.basic_price else None,
            "pack_group": style.pack_group,
            "sum_of_pack": style.sum_of_pack,
            "is_active": style.is_active,
            "is_new_arrival": style.is_new_arrival,
            "image_path": style.image_path,
            "gsa_item_id": style.external_gsa_item_id,
            "fabric_content": fabric_content,
            "country_of_origin": country_of_origin,
            "qty_available": total_avail,
            "qty_on_hand": total_hand,
            "in_stock": total_avail > 0,
            "color_count": len(colors),
            "colors": colors,
            "images": images,
            "tier_prices": tier_prices,
            "last_synced": style.last_gsa_sync_at.isoformat() if style.last_gsa_sync_at else None,
        },
    })
'''
new = '''@ajapp_proxy_bp.route("/products/<product_id>", methods=["GET"])
def proxy_product_detail(product_id):
    """Thin route shell over canonical AJ App product-detail assembler."""
    from app.assemblers.product import ProductNotFoundError, assemble_product_detail

    try:
        product = assemble_product_detail(product_id)
    except ProductNotFoundError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404

    return jsonify({"ok": True, "product": product})
'''
if old not in text:
    raise SystemExit('old route block not found')
route_path.write_text(text.replace(old, new))
