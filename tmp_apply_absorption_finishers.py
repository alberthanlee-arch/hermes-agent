from pathlib import Path

cust_src = Path('/tmp/tmp_customer_list_assembler.py').read_text()
Path('/srv/dna-erp/app/assemblers/customer_list.py').write_text(cust_src)
Path('/srv/dna-erp/app/assemblers/product_admin.py').write_text(Path('/tmp/tmp_product_admin_assembler.py').read_text())

cust_route = Path('/srv/dna-erp/app/routes/customers.py')
text = cust_route.read_text()
text = text.replace('''@customers_bp.route("/search", methods=["GET"])
@permission_required("customers:read")
def customer_search():
''', '''from app.assemblers.customer_list import build_cached_customer_summary, build_customer_search_row


@customers_bp.route("/search", methods=["GET"])
@permission_required("customers:read")
def customer_search():
''')
old_rows = '''    rows = []
    for c in paged:
        cn_lower = c["cn"].strip().lower()
        is_dup = cn_lower in dup_contacts if cn_lower else False
        dup_count = contact_counts.get(cn_lower, 0) if is_dup else 0
        rows.append({
            "id": c["id"],
            "company_name": c["n"],
            "contact_name": c["cn"],
            "phone": c["ph"],
            "email": c["em"],
            "address": c["ad"],
            "city": c["city"],
            "state": c["state"],
            "gsa_url": c["url"],
            "is_duplicate_contact": is_dup,
            "duplicate_count": dup_count,
        })
'''
new_rows = '''    rows = []
    for c in paged:
        cn_lower = c["cn"].strip().lower()
        dup_count = contact_counts.get(cn_lower, 0) if cn_lower in dup_contacts else 0
        rows.append(build_customer_search_row(c, duplicate_count=dup_count))
'''
text = text.replace(old_rows, new_rows)
old_detail = '''    return jsonify({
        "ok": True,
        "customer": {
            "id": c["id"],
            "n": c["n"],
            "cn": c["cn"],
            "ph": c["ph"],
            "ph2": c.get("ph2", ""),
            "em": c["em"],
            "ad": c["ad"],
            "city": c["city"],
            "state": c["state"],
            "url": c.get("url", ""),
        },
    })
'''
new_detail = '''    return jsonify({
        "ok": True,
        "customer": build_cached_customer_summary(c),
    })
'''
text = text.replace(old_detail, new_detail)
cust_route.write_text(text)

proxy_route = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
proxy_text = proxy_route.read_text()
old_proxy_summary = '''    return jsonify({
        "ok": True,
        "customer": {
            "id": c["id"],
            "n": c["n"],
            "cn": c["cn"],
            "ph": c["ph"],
            "ph2": c.get("ph2", ""),
            "em": c["em"],
            "ad": c["ad"],
            "city": c["city"],
            "state": c["state"],
            "url": c.get("url", ""),
        },
    })
'''
new_proxy_summary = '''    from app.assemblers.customer_list import build_cached_customer_summary
    return jsonify({
        "ok": True,
        "customer": build_cached_customer_summary(c),
    })
'''
proxy_text = proxy_text.replace(old_proxy_summary, new_proxy_summary)
proxy_route.write_text(proxy_text)

prod_admin_route = Path('/srv/dna-erp/app/routes/product_admin.py')
prod_text = prod_admin_route.read_text()
prod_text = prod_text.replace('''def _product_admin_json(style):
    """Admin product list item — includes inventory signal."""
    # Aggregate inventory across all colors/sizes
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
''', '''from app.assemblers.product_admin import build_product_admin_row


def _product_admin_json(style):
    return build_product_admin_row(style)
''')
prod_admin_route.write_text(prod_text)
