from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
Path('/srv/dna-erp/app/assemblers/product_list.py').write_text(Path('/tmp/tmp_product_list_assembler.py').read_text())
Path('/srv/dna-erp/tests/test_ajapp_product_list_assembler.py').write_text(Path('/tmp/tmp_product_list_test.py').read_text())

path = Path('/srv/dna-erp/app/routes/ajapp_proxy_products_list.py')
text = path.read_text()
text = text.replace('''    items = []
    for style, category_name, rack_qty, available_qty, committed_qty, purchase_qty in rows:
        media = _media_summary(style)
        items.append({
            "id": style.id,
            "item_code": style.item_code,
            "item_name": style.item_name,
            "description": style.description,
            "category": category_name,
            "basic_price": float(style.basic_price) if style.basic_price is not None else None,
            "pack_group": style.pack_group,
            "sum_of_pack": style.sum_of_pack,
            "is_active": bool(style.is_active),
            "is_new_arrival": bool(style.is_new_arrival),
            "image_path": normalize_image_url(style.image_path),
            "external_gsa_item_id": style.external_gsa_item_id,
            "created_at": style.created_at.isoformat() if style.created_at else None,
            "updated_at": style.updated_at.isoformat() if style.updated_at else None,
            "rack_qty": int(rack_qty or 0),
            "available_qty": int(available_qty or 0),
            "order_qty": int(committed_qty or 0),
            "pull_qty": None,
            "purchase_qty": int(purchase_qty or 0),
            "primary_image": media["primary_image"],
            "primary_image_url": media["primary_image_url"],
            "color_preview_url": media["color_preview_url"],
            "asset_count": media["asset_count"],
            "img_api": media["img_api"],
            "color_image": media["color_image"],
            "swatch_image": media["swatch_image"],
            "color_items": media["color_items"],
            "has_real_media": media["has_real_media"],
        })
''', '''    from app.assemblers.product_list import build_product_list_item

    items = []
    for style, category_name, rack_qty, available_qty, committed_qty, purchase_qty in rows:
        media = _media_summary(style)
        media = dict(media)
        media["primary_image"] = media["primary_image"]
        items.append(
            build_product_list_item(
                style,
                category_name=category_name,
                rack_qty=rack_qty,
                available_qty=available_qty,
                committed_qty=committed_qty,
                purchase_qty=purchase_qty,
                media=media,
            )
        )
''')
path.write_text(text)
