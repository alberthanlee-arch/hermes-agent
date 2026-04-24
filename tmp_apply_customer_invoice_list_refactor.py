from pathlib import Path

Path('/srv/dna-erp/app/assemblers').mkdir(parents=True, exist_ok=True)
Path('/srv/dna-erp/app/assemblers/customer_list.py').write_text(Path('/tmp/tmp_customer_list_assembler.py').read_text())
Path('/srv/dna-erp/app/assemblers/invoice_list.py').write_text(Path('/tmp/tmp_invoice_list_assembler.py').read_text())
Path('/srv/dna-erp/tests/test_ajapp_customer_list_assembler.py').write_text(Path('/tmp/tmp_customer_list_test.py').read_text())
Path('/srv/dna-erp/tests/test_ajapp_invoice_list_assembler.py').write_text(Path('/tmp/tmp_invoice_list_test.py').read_text())

cust_path = Path('/srv/dna-erp/app/routes/ajapp_proxy_customers_list.py')
text = cust_path.read_text()
text = text.replace('''def _assemble_addr(addr_row):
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


''', 'from app.assemblers.customer_list import assemble_customer_addr, build_customer_gateway_truth, build_customer_list_row\n\n\ndef _assemble_addr(addr_row):\n    return assemble_customer_addr(addr_row)\n\n\n')
old_rows = '''    out_rows = []
    for r in page_rows:
        gsa_id = r["external_gsa_customer_id"]
        contact = contact_by_cust.get(r["id"])
        addr_row = addr_by_cust.get(r["id"])
        agg = inv_agg.get(gsa_id, {})
        last = last_inv_by_cust.get(gsa_id)

        # Flag: "new" = created within last 30 days, "contract" = contract tier
        # (T1/T2 — LOYALTY / SHOWROOM OFF), else None. These are deliberate
        # heuristics, not synthetic data.
        flag = None
        if r["customer_tier_level"] in (1241, 1242):
            flag = "contract"
        if r["created_at"]:
            created_at = r["created_at"]
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            if (now_ts - created_at).days <= 30:
                # "new" flag wins over contract so recent sign-ups surface
                flag = "new"

        out_rows.append({
            "id": gsa_id if gsa_id is not None else r["id"],
            "erpId": r["id"],
            "name": r["company_name"] or r["dba_name"] or "—",
            "addr": _assemble_addr(addr_row) or "—",
            "contact": (contact or {}).get("name") or "—",
            "phone": (contact or {}).get("phone") or "",
            "tier": _TIER_LABEL.get(r["customer_tier_level"], "—"),
            "lifetime": round(agg.get("lifetime", 0.0), 2),
            "ytd": round(agg.get("ytd", 0.0), 2),
            "lastOrder": last if last and last.get("id") else None,
            "flag": flag,
        })
'''
new_rows = '''    out_rows = []
    for r in page_rows:
        gsa_id = r["external_gsa_customer_id"]
        out_rows.append(
            build_customer_list_row(
                r,
                contact=contact_by_cust.get(r["id"]),
                addr_row=addr_by_cust.get(r["id"]),
                agg=inv_agg.get(gsa_id, {}),
                last=last_inv_by_cust.get(gsa_id),
                now_ts=now_ts,
            )
        )
'''
if old_rows not in text:
    raise SystemExit('customer rows block not found')
text = text.replace(old_rows, new_rows)
text = text.replace('''            gateway_truth = {
                "source": "app.gsa.gateway.search_customers_resilient",
                "query": q,
                "count": len((gw or {}).get("items") or []),
                "items": (gw or {}).get("items") or [],
            }
''', '            gateway_truth = build_customer_gateway_truth(gw, q)\n')
cust_path.write_text(text)

inv_path = Path('/srv/dna-erp/app/routes/ajapp_proxy_invoices_list.py')
inv_text = inv_path.read_text()
inv_text = inv_text.replace('''def _classify_status(row) -> str:
    """Classify a single invoice row into paid/partial/open/overdue/declined.

    Mirrors the design-handoff InvStatusBadge/InvStatusDot component logic.
    """
    wf = (row.get("workflow_status") or "active").lower()
    if wf == "declined":
        return "declined"
    bal = float(row.get("balance") or 0.0)
    pay_status = (row.get("payment_status") or "").lower()
    due = row.get("due_date")
    if bal <= 0 and pay_status == "paid":
        return "paid"
    if pay_status == "partial" or (pay_status != "paid" and bal > 0 and float(row.get("paid_amount") or 0.0) > 0):
        # partial only if overdue? No — partial covers any partial-paid regardless of due.
        # But overdue dominates partial visually per handoff ("overdue" = red, "partial" = amber)
        if due and isinstance(due, date) and due < date.today() and bal > 0:
            return "overdue"
        return "partial"
    if bal > 0 and due and isinstance(due, date) and due < date.today():
        return "overdue"
    return "open"


def _assemble_ship_addr(row):
    parts = []
    a1 = row.get("ship_address1") or ""
    if a1:
        parts.append(a1)
    tail_bits = [p for p in (row.get("ship_city"), row.get("ship_state")) if p]
    tail = ", ".join(tail_bits)
    if tail and row.get("ship_zipcode"):
        tail = tail + " " + row["ship_zipcode"]
    elif row.get("ship_zipcode"):
        tail = row["ship_zipcode"]
    if tail:
        parts.append(tail)
    return ", ".join(parts) if parts else None


''', 'from app.assemblers.invoice_list import assemble_invoice_ship_addr, build_invoice_list_row, classify_invoice_status\n\n\ndef _classify_status(row):\n    return classify_invoice_status(row)\n\n\ndef _assemble_ship_addr(row):\n    return assemble_invoice_ship_addr(row)\n\n\n')
old_inv_rows = '''    out_rows = []
    for r in page_rows:
        rd = dict(r)
        rd["balance"] = float(rd.get("balance") or 0.0)
        rd["paid_amount"] = float(rd.get("paid_amount") or 0.0)
        rd["grand_total"] = float(rd.get("grand_total") or 0.0)
        status = _classify_status(rd)

        out_rows.append({
            "id": rd.get("invoice_number") or rd["id"],
            "erpId": rd["id"],
            "company": rd.get("customer_name") or "—",
            "contact": "",  # invoice rows don't carry a dedicated contact name
            "addr": _assemble_ship_addr(rd) or "—",
            "orderRef": rd.get("so_reference") or "",
            "invoiceDate": rd["invoice_date"].isoformat() if rd.get("invoice_date") else None,
            "dueDate": rd["due_date"].isoformat() if rd.get("due_date") else None,
            "shipDate": rd["ship_date"].isoformat() if rd.get("ship_date") else None,
            "amount": round(rd["grand_total"], 2),
            "qty": qty_by_inv.get(rd["id"], 0),
            "payments": round(rd["paid_amount"], 2),
            "balance": round(rd["balance"], 2),
            "terms": rd.get("terms") or "",
            "paymentType": (rd.get("payment_type") or "").upper(),
            "status": status,
        })
'''
new_inv_rows = '''    out_rows = []
    for r in page_rows:
        out_rows.append(build_invoice_list_row(dict(r), qty_by_inv=qty_by_inv))
'''
if old_inv_rows not in inv_text:
    raise SystemExit('invoice rows block not found')
inv_text = inv_text.replace(old_inv_rows, new_inv_rows)
inv_path.write_text(inv_text)
