from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
customer_src = Path('/tmp/tmp_customer_assembler.py').read_text()
Path('/srv/dna-erp/app/assemblers/customer.py').write_text(customer_src)

tests_path = Path('/srv/dna-erp/tests/test_ajapp_customer_assembler.py')
tests_path.write_text(Path('/tmp/tmp_customer_test.py').read_text())

route_path = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
text = route_path.read_text()
old = '''@ajapp_proxy_bp.route("/customer/<customer_id>/detail", methods=["GET"])
def proxy_customer_structured_detail(customer_id):
    """Return structured customer detail from GSA live API.

    Fetches real-time data from GSA Mobile API including:
    - Customer identity (code, company name, DBA, license, status)
    - Tier level with display name
    - All addresses (billing + shipping) with structured fields
    - All contacts with name, email, phone, title
    - Creation date

    This is the truth endpoint for the customer detail surface.
    """
    try:
        cid = int(customer_id)
    except (ValueError, TypeError):
        return jsonify({"ok": False, "error": "Invalid customer ID"}), 400

    try:
        result = gsa.get_customer(cid)
    except Exception as exc:
        logger.error("GSA customer fetch failed for %s: %s", customer_id, exc)
        return jsonify({"ok": False, "error": "Failed to fetch customer from GSA"}), 502

    if not result.get("success"):
        return jsonify({"ok": False, "error": "Customer not found in GSA"}), 404

    data = result.get("data", {})

    # Parse addresses
    raw_addresses = data.get("Addresses") or []
    billing_address = None
    shipping_addresses = []
    for addr in raw_addresses:
        formatted = _format_address(addr)
        if not formatted:
            continue
        # Skip empty addresses (no address1, no city)
        if not formatted["address1"] and not formatted["city"]:
            continue
        if formatted["is_billing"]:
            billing_address = formatted
        else:
            shipping_addresses.append(formatted)

    # Parse contacts
    raw_contacts = data.get("Contacts") or []
    contacts = [_format_contact(c) for c in raw_contacts if c]
    contacts = [c for c in contacts if c and (c["name"] or c["email"] or c["phone"])]

    # Resolve tier name
    tier_id = data.get("CustomerTierLevel")
    tiers = _get_tier_map()
    tier_name = tiers.get(tier_id, "Unknown")

    # Status mapping
    status_val = data.get("Status")
    status_map = {1: "Active", 0: "Inactive"}
    status_text = status_map.get(status_val, str(status_val) if status_val is not None else "Unknown")

    return jsonify({
        "ok": True,
        "customer": {
            "customer_id": data.get("CustomerId"),
            "code": data.get("Code") or "",
            "company_name": data.get("CompanyName") or "",
            "dba": data.get("Dba") or "",
            "license": data.get("License") or "",
            "status": status_text,
            "status_code": status_val,
            "sales_type": data.get("SalesType"),
            "tier_level_id": tier_id,
            "tier_level_name": tier_name,
            "created_on": data.get("CreatedOn") or "",
            "billing_address": billing_address,
            "shipping_addresses": shipping_addresses,
            "contacts": contacts,
            "gsa_url": f"http://gsa.dnacouturela.com/Customer/Detail/{cid}",
        },
    })
'''
new = '''@ajapp_proxy_bp.route("/customer/<customer_id>/detail", methods=["GET"])
def proxy_customer_structured_detail(customer_id):
    """Thin route shell over canonical AJ App customer-detail assembler."""
    from app.assemblers.customer import (
        CustomerNotFoundError,
        InvalidCustomerIdError,
        assemble_customer_detail,
    )

    try:
        customer = assemble_customer_detail(
            customer_id,
            tier_map_fetcher=_get_tier_map,
        )
    except InvalidCustomerIdError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except CustomerNotFoundError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404
    except Exception as exc:
        logger.error("GSA customer fetch failed for %s: %s", customer_id, exc)
        return jsonify({"ok": False, "error": "Failed to fetch customer from GSA"}), 502

    return jsonify({"ok": True, "customer": customer})
'''
if old not in text:
    raise SystemExit('old customer route block not found')
route_path.write_text(text.replace(old, new))
