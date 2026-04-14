"""Management CLI for DNA ERP.

Usage (on VPS):
  python manage.py seed             — seed roles, permissions, admin user
  python manage.py sync-tiers       — pull tier definitions from GSA
  python manage.py sync-products    — pull all products from GSA (batch)
  python manage.py sync-product XX  — pull single product by ItemCode
  python manage.py sync-customers   — pull customer ID list from GSA and sync
  python manage.py db-status        — show table row counts
  python manage.py sync-browse      — pull colors+images from website browse API
  python manage.py sync-orders [N]  — pull sales order history from GSA (web scrape)
  python manage.py sync-catalog     — full catalog sync via website browse (colors + images)
  python manage.py sync-invoices    — sync invoices from GSA admin (list only)
  python manage.py sync-invoices 500 --detail — sync invoices with full detail + line items
  python manage.py sync-pos         — pull purchase orders from GSA (web scrape)
"""
import sys
import logging

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def _to_int(val):
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def cmd_seed():
    from seed import seed
    seed()


def _extract_tier_list(raw_data):
    """Extract a list of tier dicts from GSA config response data.

    GSA may return data as:
      - a list of tier dicts (ideal)
      - a single tier dict
      - a wrapper dict with tiers nested under a key
    """
    if isinstance(raw_data, list):
        return raw_data
    if isinstance(raw_data, dict):
        # Check for nested list under common keys
        for key in ("Tiers", "TierList", "Items", "Value", "data"):
            nested = raw_data.get(key)
            if isinstance(nested, list):
                return nested
        # Single tier dict — wrap it
        if (raw_data.get("TierId") or raw_data.get("Id")
                or raw_data.get("TierLevel") or raw_data.get("BasicFieldSelectId")):
            return [raw_data]
    return []


def cmd_sync_tiers():
    from app import create_app, db
    from app.gsa import client as gsa
    from app.models.product import PriceTier

    app = create_app()
    with app.app_context():
        result = gsa.get_config("TIER")
        if not result.get("success"):
            logger.error(f"GSA returned failure: {result}")
            return

        raw_data = result.get("data", [])
        logger.info(f"GSA TIER config data type={type(raw_data).__name__}, "
                     f"preview={str(raw_data)[:300]}")
        # Config data may be a dict with tiers nested under a key,
        # a list of tier dicts, or a single tier dict.
        tiers = _extract_tier_list(raw_data)
        logger.info(f"Extracted {len(tiers)} tier(s) from config data")

        count = 0
        for t in tiers:
            tier_id = t.get("TierId") or t.get("Id") or _to_int(t.get("BasicFieldSelectId"))
            tier_name = (t.get("TierName") or t.get("Name")
                         or t.get("FieldText") or f"Tier {tier_id}")
            tier_level = (t.get("TierLevel") or _to_int(t.get("FieldValue"))
                          or tier_id)
            if tier_level is None:
                continue

            existing = PriceTier.query.filter_by(tier_level=tier_level).first()
            if existing:
                existing.tier_name = tier_name
                existing.external_gsa_tier_id = tier_id
            else:
                db.session.add(PriceTier(
                    tier_level=tier_level, tier_name=tier_name, external_gsa_tier_id=tier_id))
            count += 1

        db.session.commit()
        logger.info(f"Synced {count} tiers from GSA")


def cmd_sync_products(limit=50):
    from app import create_app, db
    from app.gsa import client as gsa
    from app.routes.product_sync import _upsert_product, _extract_products_from_detail

    app = create_app()
    with app.app_context():
        logger.info("Fetching product list from GSA...")
        codes_result = gsa.get_all_product_codes()
        if not codes_result.get("success"):
            logger.error(f"GSA returned failure: {codes_result}")
            return

        all_products = codes_result.get("data", [])
        if isinstance(all_products, dict):
            all_products = [all_products]

        total = len(all_products)
        logger.info(f"Found {total} products in GSA, syncing up to {limit}...")

        synced = 0
        errors = 0
        for i, product_data in enumerate(all_products[:limit]):
            # product_data may be a string (ItemCode) or a dict
            if isinstance(product_data, str):
                item_code = product_data
            else:
                item_code = product_data.get("ItemCode") or product_data.get("Code")
            if not item_code:
                continue
            try:
                # If we have a dict with full data, use it directly
                if isinstance(product_data, dict) and (product_data.get("ItemCode") and product_data.get("Description")):
                    _upsert_product(product_data)
                else:
                    # Only have a code — fetch full detail
                    detail = gsa.get_product_detail(item_code)
                    if detail.get("success") and detail.get("data"):
                        items = _extract_products_from_detail(detail["data"])
                        if items:
                            _upsert_product(items[0])
                synced += 1
                if (i + 1) % 10 == 0:
                    db.session.commit()
                    logger.info(f"  ...{i + 1}/{min(total, limit)} synced")
            except Exception as e:
                logger.warning(f"Failed to sync {item_code}: {e}")
                errors += 1

        db.session.commit()
        logger.info(f"Done: synced {synced}, errors {errors}, total in GSA {total}")


def cmd_sync_product(item_code):
    from app import create_app, db
    from app.gsa import client as gsa
    from app.routes.product_sync import _upsert_product, _extract_products_from_detail

    app = create_app()
    with app.app_context():
        logger.info(f"Fetching product {item_code} from GSA...")
        result = gsa.get_product_detail(item_code)
        if not result.get("success"):
            logger.error(f"GSA returned failure: {result}")
            return

        products = _extract_products_from_detail(result.get("data", []))
        if not products:
            logger.error(f"No product data for {item_code}")
            return

        style = _upsert_product(products[0])
        db.session.commit()
        logger.info(f"Synced: {style.item_code} — {style.item_name} "
                     f"({len(style.colors)} colors, {len(style.tier_prices)} tier prices)")


def cmd_sync_customers(limit=100):
    from app import create_app, db
    from app.gsa import client as gsa
    from app.routes.gsa_bridge import _sync_customer_from_data

    app = create_app()
    with app.app_context():
        logger.info("Fetching customer list from GSA...")
        result = gsa.get_customer(0)  # id=0 returns list
        if not result.get("success"):
            logger.error(f"GSA returned failure: {result}")
            return

        customers = result.get("data", [])
        if isinstance(customers, dict):
            customers = [customers]

        total = len(customers)
        logger.info(f"Found {total} customers in GSA, syncing up to {limit}...")

        synced = 0
        errors = 0
        for i, cust in enumerate(customers[:limit]):
            # Handle both int IDs and dict objects
            if isinstance(cust, int):
                cid = cust
            else:
                cid = cust.get("CustomerId") or cust.get("Id")


            try:
                detail_result = gsa.get_customer(cid)
                if detail_result.get("success") and detail_result.get("data"):
                    _sync_customer_from_data(cid, detail_result["data"])
                    synced += 1
                if (i + 1) % 10 == 0:
                    db.session.commit()
                    logger.info(f"  ...{i + 1}/{min(total, limit)} synced")
            except Exception as e:
                logger.warning(f"Failed to sync customer {cid}: {e}")
                errors += 1

        db.session.commit()
        logger.info(f"Done: synced {synced}, errors {errors}, total in GSA {total}")


def cmd_db_status():
    from app import create_app, db
    from sqlalchemy import text

    app = create_app()
    with app.app_context():
        tables = [
            "users", "roles", "permissions",
            "customer_accounts", "website_accounts", "customer_account_mappings",
            "styles", "style_colors", "style_sizes", "categories",
            "price_tiers", "tier_prices", "pack_ratios", "product_images",
            "inventory_snapshots",
            "carts", "cart_items", "orders", "order_line_items",
            "invoices", "invoice_line_items",
            "vendors", "purchase_orders", "purchase_order_items",
            "receiving_records", "receiving_items",
            "audit_events",
        ]
        logger.info("Table row counts:")
        for table in tables:
            try:
                result = db.session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.scalar()
                logger.info(f"  {table:30s} {count:>8}")
            except Exception:
                logger.info(f"  {table:30s}    (n/a)")


def cmd_sync_browse(limit=2000):
    """Sync products from the website browse API (api.dnacouture.net).

    Uses the public browse endpoint which returns color and image data.
    The GSA mobile API credentials are currently invalid (401), so this
    is the working path for product enrichment.

    Two-pass approach:
      1. Paginate browse to get all products with basic color data
      2. Enrich in batches of 20 via ?styles= to get per-color image URLs
    """
    import requests
    from datetime import datetime, timezone
    from app import create_app, db
    from app.models.product import Style, StyleColor, ProductImage, Category

    BROWSE_URL = "https://api.dnacouture.net/api/website-product-browse"
    PAGE_SIZE = 50

    app = create_app()
    with app.app_context():
        page = 1
        total_synced = 0
        total_colors = 0
        total_images = 0
        total_pages = None

        while True:
            if total_pages and page > total_pages:
                break
            if total_synced >= limit:
                break

            logger.info(f"Fetching browse page {page} (pagesize={PAGE_SIZE})...")
            try:
                resp = requests.get(BROWSE_URL, params={
                    "sorting": "newdesc",
                    "pagesize": PAGE_SIZE,
                    "page": page,
                }, timeout=30)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                logger.error(f"Browse API error on page {page}: {e}")
                break

            products = data.get("products", [])
            pagination = data.get("pagination", {})
            total_pages = pagination.get("totalPage", 1)

            if not products:
                break

            # Collect style codes for enrichment (per-color images)
            style_codes = [p.get("style") for p in products if p.get("style")]

            # Fetch enriched data — try batch first, fall back to individual
            enriched_map = {}
            enrich_miss = 0
            for batch_start in range(0, len(style_codes), 20):
                batch = style_codes[batch_start:batch_start + 20]
                try:
                    enrich_resp = requests.get(BROWSE_URL, params={
                        "styles": ",".join(batch),
                    }, timeout=30)
                    enrich_resp.raise_for_status()
                    enrich_data = enrich_resp.json()
                    for ep in enrich_data.get("products", []):
                        enriched_map[ep.get("style")] = ep
                except Exception:
                    # Batch failed — try each style individually
                    for sc in batch:
                        if sc in enriched_map:
                            continue
                        try:
                            r = requests.get(BROWSE_URL, params={
                                "styles": sc,
                            }, timeout=15)
                            if r.status_code == 200:
                                rd = r.json()
                                for ep in rd.get("products", []):
                                    enriched_map[ep.get("style")] = ep
                            else:
                                enrich_miss += 1
                        except Exception:
                            enrich_miss += 1

            for product in products:
                style_code = product.get("style")
                if not style_code:
                    continue

                enriched = enriched_map.get(style_code, product)

                # Upsert style
                style = Style.query.filter_by(item_code=style_code).first()
                if not style:
                    style = Style(item_code=style_code)
                    db.session.add(style)

                style.item_name = enriched.get("description") or style.item_name or style_code
                style.description = enriched.get("description")
                style.web_category = enriched.get("category")
                if enriched.get("price"):
                    style.basic_price = enriched["price"]
                style.sum_of_pack = _to_int(enriched.get("pack_qty"))
                style.external_gsa_item_id = _to_int(enriched.get("product_id"))
                style.image_path = enriched.get("primary_image")
                style.is_active = True
                style.sync_source = "website-browse-api"
                style.last_gsa_sync_at = datetime.now(timezone.utc)

                # Sync category
                cat_name = enriched.get("category")
                if cat_name:
                    cat = Category.query.filter_by(name=cat_name).first()
                    if not cat:
                        slug = cat_name.lower().replace(" ", "-").replace("/", "-")
                        cat = Category(name=cat_name, slug=slug)
                        db.session.add(cat)
                        db.session.flush()
                    style.category_id = cat.id

                db.session.flush()

                # Sync colors
                colors = enriched.get("colors", [])
                for ci, cd in enumerate(colors):
                    color_name = cd.get("color")
                    if not color_name:
                        continue

                    sc = StyleColor.query.filter_by(
                        style_id=style.id, color_code=color_name
                    ).first()
                    if not sc:
                        sc = StyleColor(style_id=style.id, color_code=color_name)
                        db.session.add(sc)

                    sc.color_name = color_name
                    sc.is_active = True
                    sc.image_path = cd.get("image")
                    sc.external_gsa_color_id = _to_int(cd.get("attribid"))
                    sc.sort_order = ci
                    total_colors += 1

                    # Color-specific image
                    if cd.get("image"):
                        img = ProductImage.query.filter_by(
                            style_id=style.id, color_code=color_name, image_type="color"
                        ).first()
                        if not img:
                            db.session.add(ProductImage(
                                style_id=style.id,
                                color_code=color_name,
                                image_url=cd["image"],
                                image_type="color",
                                sort_order=ci,
                            ))
                            total_images += 1

                # Sync product-level images
                primary_img = enriched.get("primary_image")
                if primary_img:
                    existing = ProductImage.query.filter_by(
                        style_id=style.id, color_code=None, image_type="primary"
                    ).first()
                    if not existing:
                        db.session.add(ProductImage(
                            style_id=style.id,
                            color_code=None,
                            image_url=primary_img,
                            image_type="primary",
                            sort_order=0,
                        ))
                        total_images += 1

                for ii, img_url in enumerate(enriched.get("images", [])):
                    if img_url == primary_img:
                        continue
                    existing = ProductImage.query.filter_by(
                        style_id=style.id, image_url=img_url
                    ).first()
                    if not existing:
                        db.session.add(ProductImage(
                            style_id=style.id,
                            color_code=None,
                            image_url=img_url,
                            image_type="alternate",
                            sort_order=ii + 1,
                        ))
                        total_images += 1

                total_synced += 1

            db.session.commit()
            logger.info(f"  Page {page}/{total_pages}: {len(products)} products, "
                        f"enriched {len(enriched_map)}/{len(style_codes)}, miss {enrich_miss} "
                        f"(running: {total_synced} styles, {total_colors} colors, {total_images} images)")
            page += 1

        db.session.commit()
        logger.info(f"Done: {total_synced} styles, {total_colors} color records, "
                     f"{total_images} image records from website browse API")



def cmd_sync_catalog():
    """Full catalog sync via website product browse API — colors + images."""
    from app import create_app, db
    from app.routes.product_sync import sync_catalog_from_browse

    app = create_app()
    with app.app_context():
        logger.info("Starting full catalog sync via website browse API...")
        result = sync_catalog_from_browse(pagesize=20)
        logger.info(f"Done: synced {result['synced']}, errors {result['errors']}, "
                     f"total in GSA {result['total_in_gsa']}")
        if result.get("error_details"):
            for ed in result["error_details"][:10]:
                logger.warning(f"  Error: {ed}")



def cmd_sync_invoices(limit=10000, detail=False, skip_enriched=True):
    """Sync invoices from GSA admin web interface.

    Delegates to app.sync.invoice_sync module.
    Phase 1: List sync (summary data)
    Phase 2: Detail sync (header fields + line items) — use --detail flag
    """
    from app import create_app
    from app.sync.invoice_sync import sync_invoice_list, sync_invoice_details

    app = create_app()
    with app.app_context():
        list_stats = sync_invoice_list(page_size=limit)
        logger.info(f"List sync: {list_stats}")

        if detail:
            detail_stats = sync_invoice_details(
                limit=limit,
                skip_enriched=skip_enriched,
            )
            logger.info(f"Detail sync: {detail_stats}")
        else:
            logger.info("Skipping detail fetch (use --detail to also fetch full invoice data)")



def cmd_sync_color_images(limit=2000):
    """Enrich style_colors with per-color images from GSA mobile API.

    The website browse API doesn't provide per-color image URLs for most styles.
    The GSA mobile API product detail (GET /api/product?search={ItemCode}) returns
    ProductAttribs with ImageUrl per color. This command fills the gap.
    """
    from datetime import datetime, timezone
    from app import create_app, db
    from app.gsa import client as gsa
    from app.models.product import Style, StyleColor, ProductImage

    GSA_IMAGE_BASE = "https://www.dnacouturela.com"

    app = create_app()
    with app.app_context():
        # Find styles that have colors without images
        styles = db.session.query(Style).join(StyleColor).filter(
            StyleColor.image_path.is_(None)
        ).distinct().limit(limit).all()

        total = len(styles)
        logger.info(f"Found {total} styles needing color image enrichment...")

        enriched = 0
        colors_updated = 0
        images_added = 0
        errors = 0

        for i, style in enumerate(styles):
            try:
                result = gsa.get_product_detail(style.item_code)
                if not result.get("success"):
                    errors += 1
                    continue

                data = result.get("data", {})
                products = data.get("products", []) if isinstance(data, dict) else data
                if isinstance(products, dict):
                    products = [products]
                if not products:
                    errors += 1
                    continue

                product = products[0]
                attribs = product.get("ProductAttribs", [])

                for attrib in attribs:
                    color_name = attrib.get("AttributeName")
                    image_url = attrib.get("ImageUrl")
                    attrib_id = attrib.get("ProductAttrbId")

                    if not color_name or not image_url:
                        continue

                    # Make absolute URL
                    if image_url.startswith("/"):
                        image_url = GSA_IMAGE_BASE + image_url

                    # Find matching color record
                    sc = StyleColor.query.filter_by(
                        style_id=style.id, color_code=color_name
                    ).first()
                    if not sc:
                        # Try matching by attrib ID
                        sc = StyleColor.query.filter_by(
                            style_id=style.id, external_gsa_color_id=attrib_id
                        ).first()

                    if sc and not sc.image_path:
                        sc.image_path = image_url
                        colors_updated += 1

                        # Add color image to product_images if not exists
                        existing = ProductImage.query.filter_by(
                            style_id=style.id, color_code=sc.color_code, image_type="color"
                        ).first()
                        if not existing:
                            db.session.add(ProductImage(
                                style_id=style.id,
                                color_code=sc.color_code,
                                image_url=image_url,
                                image_type="color",
                                sort_order=sc.sort_order or 0,
                            ))
                            images_added += 1

                enriched += 1

                if (i + 1) % 25 == 0:
                    db.session.commit()
                    logger.info(f"  ...{i + 1}/{total}: {colors_updated} colors updated, "
                                f"{images_added} images added, {errors} errors")

            except Exception as e:
                logger.warning(f"Failed to enrich {style.item_code}: {e}")
                errors += 1

        db.session.commit()
        logger.info(f"Done: {enriched}/{total} styles enriched, "
                    f"{colors_updated} color images updated, "
                    f"{images_added} product images added, {errors} errors")


def cmd_sync_orders(limit=2000, max_pages=None):
    """Sync sales orders from the paginated GSA SalesOrder list.

    Primary path:
    - discover order ids from `/SalesOrder?page=N`
    - fetch header from `/SalesOrder/Detail/{id}`
    - fetch lines from `/SalesOrder/OrderDetail/{id}`

    Fallback path:
    - if the web-list scraper fails, use the Mobile-API range scanner.
    """
    from datetime import datetime, timezone
    from app import create_app, db
    from app.models.sales_order import SalesOrder, SalesOrderLine
    from app.models.customer import CustomerAccount

    app = create_app()
    with app.app_context():
        discovered = False
        try:
            from app.gsa.web_session import get_sales_order_ids, get_sales_order_header, get_sales_order_lines
            page_budget = int(max_pages) if max_pages is not None else max((int(limit) // 25) + 5, 5)
            logger.info("Step 1: Scraping SalesOrder list pages from GSA (max_pages=%s)...", page_budget)
            order_ids = get_sales_order_ids(max_pages=page_budget)
            total = len(order_ids)
            logger.info(f"Discovered {total} orders from GSA list pages, syncing up to {limit}")
            discovered = True

            synced = 0
            errors = 0
            skipped = 0

            for i, (gsa_order_id, so_number) in enumerate(order_ids[:limit]):
                existing = SalesOrder.query.filter_by(external_gsa_order_id=gsa_order_id).first()
                if existing:
                    skipped += 1
                    if (i + 1) % 100 == 0:
                        logger.info(f"  ...{i+1}/{min(total, limit)} ({synced} new, {skipped} skip)")
                    continue

                try:
                    header = get_sales_order_header(gsa_order_id)
                    lines = get_sales_order_lines(gsa_order_id)

                    order = SalesOrder(
                        external_gsa_order_id=header["external_gsa_order_id"],
                        so_number=header.get("so_number") or so_number or f"SO1{gsa_order_id}",
                        external_gsa_customer_id=header.get("external_gsa_customer_id"),
                        company_name=header.get("company_name"),
                        status=header.get("status"),
                        order_date=header.get("order_date"),
                        ship_date=header.get("ship_date"),
                        cancel_date=header.get("cancel_date"),
                        customer_po=header.get("customer_po"),
                        payment_terms=header.get("payment_terms"),
                        ship_method=header.get("ship_method"),
                        ship_account=header.get("ship_account", ""),
                        tier_level=header.get("tier_level"),
                        memo=header.get("memo"),
                        subtotal=header.get("subtotal") or 0,
                        tax_amount=header.get("tax_amount") or 0,
                        shipping_amount=header.get("shipping_amount") or 0,
                        total_amount=header.get("total_amount") or 0,
                        total_units=header.get("total_units") or sum(l.get("qty_ordered", 0) for l in lines),
                        line_count=len(lines),
                        sync_source="gsa-web-scrape",
                        last_gsa_sync_at=datetime.now(timezone.utc),
                    )

                    if order.external_gsa_customer_id:
                        cust = CustomerAccount.query.filter_by(
                            external_gsa_customer_id=order.external_gsa_customer_id
                        ).first()
                        if cust:
                            order.customer_account_id = cust.id

                    db.session.add(order)
                    db.session.flush()

                    for line_data in lines:
                        db.session.add(SalesOrderLine(
                            order_id=order.id,
                            item_code=line_data.get("item_code"),
                            color_code=line_data.get("color_code"),
                            color_name=line_data.get("color_name"),
                            qty_ordered=line_data.get("qty_ordered") or 0,
                            unit_price=line_data.get("unit_price") or 0,
                            line_total=line_data.get("line_total") or 0,
                            sort_order=line_data.get("sort_order") or 0,
                        ))

                    synced += 1
                    if (i + 1) % 20 == 0:
                        db.session.commit()
                        logger.info(f"  ...{i+1}/{min(total, limit)} ({synced} new, {skipped} skip, {errors} err)")

                except Exception as e:
                    logger.warning(f"Failed to sync order {gsa_order_id}: {e}")
                    errors += 1
                    db.session.rollback()

            db.session.commit()
            total_orders = SalesOrder.query.count()
            total_lines = SalesOrderLine.query.count()
            logger.info(f"Done: {synced} new, {skipped} skipped, {errors} errors. DB: {total_orders} orders, {total_lines} lines")

        except Exception as e:
            logger.warning(f"Web order scraping path unavailable, falling back to range scan: {e}")
            from app.sync.order_sync import sync_order_range
            current_max = SalesOrder.query.order_by(SalesOrder.external_gsa_order_id.desc()).with_entities(SalesOrder.external_gsa_order_id).first()
            current_max_id = current_max[0] if current_max and current_max[0] else 0
            window = max(int(limit or 2000), 1)
            if max_pages is None:
                start_id = max(1, current_max_id - window + 1) if current_max_id else 1
                end_id = current_max_id + max(250, min(window, 2000)) if current_max_id else window
            else:
                start_id = int(limit)
                end_id = int(max_pages)
                if end_id < start_id:
                    start_id, end_id = end_id, start_id
            logger.info("Order sync fallback range: start_id=%s end_id=%s", start_id, end_id)
            results = sync_order_range(start_id, end_id, skip_existing=True)
            total_orders = SalesOrder.query.count()
            logger.info(
                "Order sync fallback done: synced=%s skipped=%s not_found=%s errors=%s. DB now has %s sales_orders",
                results.get("synced", 0),
                results.get("skipped", 0),
                results.get("not_found", 0),
                results.get("errors", 0),
                total_orders,
            )


def cmd_sync_pos(resync=False):
    from app import create_app
    from app.sync.po_sync import sync_all_pos

    app = create_app()
    with app.app_context():
        logger.info("Starting purchase order sync from GSA...")
        results = sync_all_pos(skip_existing=not resync)
        logger.info(
            f"PO sync complete: synced={results['synced']}, "
            f"skipped={results['skipped']}, errors={results['errors']}"
        )
        for detail in results.get("details", [])[:10]:
            if detail.get("error"):
                logger.warning(f"  Error: {detail}")
            else:
                logger.info(f"  {detail.get('action', '?')}: {detail.get('po_number', '?')} "
                           f"({detail.get('vendor_name', '?')}, {detail.get('line_count', 0)} lines)")


COMMANDS = {
    "seed": lambda args: cmd_seed(),
    "sync-tiers": lambda args: cmd_sync_tiers(),
    "sync-products": lambda args: cmd_sync_products(limit=int(args[0]) if args else 50),
    "sync-product": lambda args: cmd_sync_product(args[0]) if args else print("Usage: manage.py sync-product <ItemCode>"),
    "sync-customers": lambda args: cmd_sync_customers(limit=int(args[0]) if args else 100),
    "db-status": lambda args: cmd_db_status(),
    "sync-browse": lambda args: cmd_sync_browse(limit=int(args[0]) if args else 2000),
    "sync-orders": lambda args: cmd_sync_orders(limit=int(args[0]) if args else 2000, max_pages=int(args[1]) if len(args) > 1 else None),
    "sync-color-images": lambda args: cmd_sync_color_images(limit=int(args[0]) if args else 2000),
    "sync-catalog": lambda args: cmd_sync_catalog(),
    "sync-invoices": lambda args: cmd_sync_invoices(
        limit=int(args[0]) if args and args[0].isdigit() else 10000,
        detail="--detail" in args or "-d" in args,
    ),
    "sync-pos": lambda args: cmd_sync_pos(resync="--resync" in args),
}


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(1)
    COMMANDS[sys.argv[1]](sys.argv[2:])


