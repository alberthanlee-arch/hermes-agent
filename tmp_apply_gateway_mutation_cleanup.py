from pathlib import Path

Path('/srv/dna-erp/tests/test_financial_gateway_wrappers.py').write_text(Path('/tmp/tmp_financial_gateway_wrapper_test.py').read_text())

gw = Path('/srv/dna-erp/app/gsa/gateway.py')
text = gw.read_text()
if 'def run_payment_reconcile(' not in text:
    marker = "def run_deposit_sync(date_start=None, date_end=None) -> dict[str, Any]:\n    from app.sync.payment_sync import sync_deposits\n    return sync_deposits(date_start=date_start, date_end=date_end)\n"
    insert = marker + "\n\ndef run_payment_reconcile(date_start=None, date_end=None, max_missing_before_tombstone=3) -> dict[str, Any]:\n    from app.sync.payment_sync import reconcile_payments\n    return reconcile_payments(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing_before_tombstone)\n\n\ndef run_credit_memo_reconcile(date_start=None, date_end=None, max_missing_before_tombstone=3) -> dict[str, Any]:\n    from app.sync.payment_sync import reconcile_credit_memos\n    return reconcile_credit_memos(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing_before_tombstone)\n\n\ndef run_deposit_reconcile(date_start=None, date_end=None, max_missing_before_tombstone=3) -> dict[str, Any]:\n    from app.sync.payment_sync import reconcile_deposits\n    return reconcile_deposits(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing_before_tombstone)\n"
    if marker not in text:
        raise SystemExit('gateway sync marker not found')
    text = text.replace(marker, insert)

gw.write_text(text)

payments = Path('/srv/dna-erp/app/routes/payments.py')
ptext = payments.read_text()
ptext = ptext.replace(
"from app.gsa.gateway import GatewayError, create_credit_memo_record, run_credit_memo_sync, run_deposit_sync, run_payment_sync\n",
"from app.gsa.gateway import GatewayError, create_credit_memo_record, run_credit_memo_sync, run_deposit_sync, run_payment_sync, run_payment_reconcile, run_credit_memo_reconcile, run_deposit_reconcile\n"
)
ptext = ptext.replace(
"    result = reconcile_payments(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n",
"    result = run_payment_reconcile(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n"
)
ptext = ptext.replace(
"    result = reconcile_credit_memos(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n",
"    result = run_credit_memo_reconcile(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n"
)
ptext = ptext.replace(
"    result = reconcile_deposits(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n",
"    result = run_deposit_reconcile(date_start=date_start, date_end=date_end, max_missing_before_tombstone=max_missing)\n"
)
payments.write_text(ptext)

credit = Path('/srv/dna-erp/app/routes/credit_memo_routes.py')
ctext = credit.read_text()
if 'from app.gsa.gateway import GatewayError, create_credit_memo_record' not in ctext:
    ctext = ctext.replace('from app.models.payment import CreditMemo\n', 'from app.models.payment import CreditMemo\nfrom app.gsa.gateway import GatewayError, create_credit_memo_record\n')
credit.write_text(ctext)

dep = Path('/srv/dna-erp/app/routes/deposit_routes.py')
dtext = dep.read_text()
if 'from app.gsa.gateway import run_deposit_sync' not in dtext:
    dtext = dtext.replace('from app.models.payment import CustomerDeposit\n', 'from app.models.payment import CustomerDeposit\nfrom app.gsa.gateway import run_deposit_sync\n')
dep.write_text(dtext)

pack = Path('/srv/dna-erp/app/routes/pack_routes.py')
pack_text = pack.read_text()
if 'from app.gsa.gateway import GatewayError, create_pack_definition, update_pack_definition, delete_pack_definition' not in pack_text:
    pack_text = pack_text.replace('from app.models.product import PackDefinition\n', 'from app.models.product import PackDefinition\nfrom app.gsa.gateway import GatewayError, create_pack_definition, update_pack_definition, delete_pack_definition\n')
pack_text = pack_text.replace('''    pack = PackDefinition(
        pack_name=pack_name,
        pack_group=pack_group,
        pack_ratio=pack_ratio,
        sum_of_pack=sum(ratios),
        sort_order=int(data.get("sort_order", 0) or 0),
    )
    db.session.add(pack)
    db.session.commit()
''', '''    try:
        pack = create_pack_definition(data)
    except GatewayError as exc:
        return jsonify({"error": str(exc)}), 400
''')
pack_text = pack_text.replace('''    if "pack_name" in data:
        pack.pack_name = data["pack_name"].strip()
    if "sort_order" in data:
        pack.sort_order = int(data["sort_order"])
    if "is_active" in data:
        pack.is_active = bool(data["is_active"])

    if "pack_group" in data or "pack_ratio" in data:
        new_group = (data.get("pack_group") or pack.pack_group).strip()
        new_ratio = (data.get("pack_ratio") or pack.pack_ratio).strip()
        try:
            ratios = [int(r) for r in new_ratio.split("-")]
        except ValueError:
            return jsonify({"error": "pack_ratio must be dash-separated integers"}), 400
        if len(new_group.split("-")) != len(ratios):
            return jsonify({"error": "pack_group and pack_ratio must have the same number of segments"}), 400
        existing = PackDefinition.query.filter(
            PackDefinition.id != pack.id,
            PackDefinition.pack_group == new_group,
            PackDefinition.pack_ratio == new_ratio,
        ).first()
        if existing:
            return jsonify({"error": "A pack with this group and ratio already exists"}), 409
        pack.pack_group = new_group
        pack.pack_ratio = new_ratio
        pack.sum_of_pack = sum(ratios)

    _audit("packs.updated", actor_id=g.current_user.id, detail={
        "pack_id": pack.id, "pack_group": pack.pack_group, "pack_ratio": pack.pack_ratio,
    })
    db.session.commit()
''', '''    try:
        pack = update_pack_definition(pack.id, data)
    except GatewayError as exc:
        status = 404 if 'not found' in str(exc).lower() else 400
        return jsonify({"error": str(exc)}), status

    _audit("packs.updated", actor_id=g.current_user.id, detail={
        "pack_id": pack.id, "pack_group": pack.pack_group, "pack_ratio": pack.pack_ratio,
    })
''')
pack_text = pack_text.replace('''    _audit("packs.deleted", actor_id=g.current_user.id, detail={
        "pack_id": pack.id, "pack_group": pack.pack_group, "pack_ratio": pack.pack_ratio,
    })
    db.session.delete(pack)
    db.session.commit()
    return jsonify({"ok": True})
''', '''    _audit("packs.deleted", actor_id=g.current_user.id, detail={
        "pack_id": pack.id, "pack_group": pack.pack_group, "pack_ratio": pack.pack_ratio,
    })
    try:
        delete_pack_definition(pack.id)
    except GatewayError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify({"ok": True})
''')
pack.write_text(pack_text)

ship = Path('/srv/dna-erp/app/routes/shipment_box_routes.py')
ship_text = ship.read_text()
if 'from app.gsa.gateway import GatewayError, create_shipment_box, update_shipment_box, delete_shipment_box' not in ship_text:
    ship_text = ship_text.replace('from app.models.product import ShipmentBox\n', 'from app.models.product import ShipmentBox\nfrom app.gsa.gateway import GatewayError, create_shipment_box, update_shipment_box, delete_shipment_box\n')
ship_text = ship_text.replace('''    box = ShipmentBox(
        name=name,
        length_in=length,
        width_in=width,
        height_in=height,
        weight_lb=weight,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(box)
    db.session.commit()
''', '''    try:
        box = create_shipment_box(data)
    except GatewayError as exc:
        return jsonify({"error": str(exc)}), 400
''')
ship_text = ship_text.replace('''    if "name" in data:
        new_name = data["name"].strip()
        if new_name and new_name != box.name:
            existing = ShipmentBox.query.filter(ShipmentBox.id != box.id, ShipmentBox.name == new_name).first()
            if existing:
                return jsonify({"error": "A box with this name already exists"}), 409
            box.name = new_name
    for field, cast in (("length_in", float), ("width_in", float), ("height_in", float), ("weight_lb", float)):
        if field in data:
            try:
                setattr(box, field, cast(data[field]))
            except (TypeError, ValueError):
                return jsonify({"error": f"{field} must be numeric"}), 400
    if "is_active" in data:
        box.is_active = bool(data["is_active"])
    db.session.commit()
''', '''    try:
        box = update_shipment_box(box.id, data)
    except GatewayError as exc:
        status = 404 if 'not found' in str(exc).lower() else 400
        return jsonify({"error": str(exc)}), status
''')
ship_text = ship_text.replace('''    _audit("shipment_box.deleted", actor_id=g.current_user.id, detail={"box_id": box.id, "name": box.name})
    db.session.delete(box)
    db.session.commit()
    return jsonify({"ok": True})
''', '''    _audit("shipment_box.deleted", actor_id=g.current_user.id, detail={"box_id": box.id, "name": box.name})
    try:
        delete_shipment_box(box.id)
    except GatewayError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify({"ok": True})
''')
ship.write_text(ship_text)
