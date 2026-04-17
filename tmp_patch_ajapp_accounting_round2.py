import subprocess

remote_script = r"""set -e
cd /srv/dna-erp
stamp=$(date +%Y%m%d%H%M%S)
for f in app/routes/ajapp_proxy.py app/static/deposits.html app/static/payment-detail.html app/static/credit-memo-detail.html app/static/credit-memo-new.html app/static/site-auth.js; do
  cp "$f" "$f.bak-ajapp-accounting-round2-$stamp"
done
python3 - <<'PY2'
from pathlib import Path
import re

# ---------- site-auth helper ----------
site_auth = Path('app/static/site-auth.js')
site_text = site_auth.read_text()
helper = '''
function ajappAuthHeaders(extraHeaders) {
  const headers = Object.assign({}, extraHeaders || {});
  const token = localStorage.getItem(AJ_TOKEN_KEY);
  if (token) headers['Authorization'] = 'Bearer ' + token;
  return headers;
}

'''
if 'function ajappAuthHeaders(extraHeaders)' not in site_text:
    site_text = site_text.replace("function ajappHasSession() {\n  return !!localStorage.getItem(AJ_TOKEN_KEY) && !!localStorage.getItem(AJ_USER_KEY);\n}\n\n", "function ajappHasSession() {\n  return !!localStorage.getItem(AJ_TOKEN_KEY) && !!localStorage.getItem(AJ_USER_KEY);\n}\n\n" + helper, 1)
    site_auth.write_text(site_text)

# ---------- ajapp_proxy routes ----------
route_path = Path('app/routes/ajapp_proxy.py')
route_text = route_path.read_text()
if 'create_credit_memo_record,' not in route_text:
    route_text = route_text.replace('    create_customer_in_gsa,\n', '    create_credit_memo_record,\n    create_customer_in_gsa,\n', 1)
marker = '# ---------------------------------------------------------------------------\n# Customer-scoped payments — reads from local ERP DB\n# ---------------------------------------------------------------------------\n'
if '@ajapp_proxy_bp.route("/payments/<payment_id>", methods=["GET"])' not in route_text:
    insert = '''# ---------------------------------------------------------------------------
# Payment / credit memo / deposit proxy detail routes
# ---------------------------------------------------------------------------

@ajapp_proxy_bp.route("/payments/<payment_id>", methods=["GET"])
def proxy_payment_detail(payment_id):
    from datetime import date
    from app.models.payment import Payment

    payment = Payment.query.get(payment_id)
    if not payment:
        try:
            gsa_id = int(payment_id)
        except (TypeError, ValueError):
            gsa_id = None
        if gsa_id is not None:
            payment = Payment.query.filter_by(external_gsa_payment_id=gsa_id).first()
    if not payment:
        return jsonify({"ok": False, "error": "Payment not found"}), 404

    result = payment.to_dict()
    result["applications"] = [a.to_dict() for a in payment.applications]
    result["external_gsa_customer_id"] = payment.external_gsa_customer_id

    days_behind = None
    stale_likely = True
    note = 'No local payment sync timestamps found yet.'
    if payment.payment_date:
        days_behind = (date.today() - payment.payment_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Payment detail comes from local AJ App sync through {payment.payment_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Payment detail is populated through {payment.payment_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-payment-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("last_synced_at"),
    }
    return jsonify(result)


@ajapp_proxy_bp.route("/credit-memos/<memo_id>", methods=["GET"])
def proxy_credit_memo_detail(memo_id):
    from datetime import date
    from app.models.payment import CreditMemo

    memo = CreditMemo.query.get(memo_id)
    if not memo:
        memo = CreditMemo.query.filter_by(credit_memo_number=memo_id).first()
    if not memo:
        return jsonify({"ok": False, "error": "Credit memo not found"}), 404

    result = memo.to_dict()
    days_behind = None
    stale_likely = True
    note = 'No local credit memo sync timestamps found yet.'
    if memo.issue_date:
        days_behind = (date.today() - memo.issue_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Credit memo detail comes from local AJ App sync through {memo.issue_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Credit memo detail is populated through {memo.issue_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-credit-memo-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("last_synced_at"),
    }
    return jsonify(result)


@ajapp_proxy_bp.route("/credit-memos/create", methods=["POST"])
@permission_required("payments:sync")
def proxy_credit_memo_create():
    payload = request.get_json(force=True, silent=True) or {}
    try:
        memo = create_credit_memo_record(payload)
        return jsonify(memo.to_dict()), 201
    except GatewayError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        logger.error("Credit memo create proxy failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 500


@ajapp_proxy_bp.route("/deposits", methods=["GET"])
def proxy_deposit_list():
    from datetime import date
    from app import db
    from app.routes.deposit_routes import _serialize_deposit
    from app.models.payment_extras import CustomerDeposit, DEPOSIT_STATUSES

    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(200, max(1, request.args.get("per_page", 25, type=int)))
    search = (request.args.get("q") or request.args.get("search") or "").strip()
    status = (request.args.get("status") or "").strip()

    query = CustomerDeposit.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(
                CustomerDeposit.deposit_number.ilike(like),
                CustomerDeposit.reference_number.ilike(like),
                CustomerDeposit.order_id.ilike(like),
            )
        )
    if status:
        statuses = [s.strip() for s in status.split(',') if s.strip() in DEPOSIT_STATUSES]
        if statuses:
            query = query.filter(CustomerDeposit.status.in_(statuses))

    freshness_total, max_deposit_date, max_updated_at, max_created_at = db.session.query(
        db.func.count(CustomerDeposit.id),
        db.func.max(CustomerDeposit.deposit_date),
        db.func.max(CustomerDeposit.updated_at),
        db.func.max(CustomerDeposit.created_at),
    ).one()

    total = query.count()
    deposits = (
        query.order_by(CustomerDeposit.deposit_date.desc(), CustomerDeposit.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    rows = [_serialize_deposit(d) for d in deposits]

    days_behind = None
    stale_likely = True
    note = 'No local deposit sync timestamps found yet.'
    if max_deposit_date:
        days_behind = (date.today() - max_deposit_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Local AJ App deposits only run through {max_deposit_date.isoformat()}; verify sync freshness before treating this as current.'
        else:
            note = f'Local AJ App deposits are populated through {max_deposit_date.isoformat()}.'

    return jsonify({
        "ok": True,
        "deposits": rows,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        },
        "freshness": {
            "source": "local-deposit-sync",
            "local_total_deposits": freshness_total,
            "max_deposit_date": max_deposit_date.isoformat() if max_deposit_date else None,
            "max_last_synced_at": max_updated_at.isoformat() if max_updated_at else None,
            "max_record_created_at": max_created_at.isoformat() if max_created_at else None,
            "local_days_behind": days_behind,
            "stale_likely": stale_likely,
            "note": note,
        },
    })


@ajapp_proxy_bp.route("/deposits/<deposit_id>", methods=["GET"])
def proxy_deposit_detail(deposit_id):
    from datetime import date
    from app.routes.deposit_routes import _serialize_deposit
    from app.models.payment_extras import CustomerDeposit

    deposit = CustomerDeposit.query.get(deposit_id)
    if not deposit:
        deposit = CustomerDeposit.query.filter_by(deposit_number=deposit_id).first()
    if not deposit:
        return jsonify({"ok": False, "error": "Deposit not found"}), 404

    result = _serialize_deposit(deposit)
    days_behind = None
    stale_likely = True
    note = 'No local deposit sync timestamps found yet.'
    if deposit.deposit_date:
        days_behind = (date.today() - deposit.deposit_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Deposit detail comes from local AJ App sync through {deposit.deposit_date.isoformat()}; verify freshness before treating it as current.'
        else:
            note = f'Deposit detail is populated through {deposit.deposit_date.isoformat()} in local AJ App sync.'
    result["freshness"] = {
        "source": "local-deposit-sync",
        "local_days_behind": days_behind,
        "stale_likely": stale_likely,
        "note": note,
        "last_synced_at": result.get("updated_at") or result.get("created_at"),
    }
    return jsonify(result)


'''
    route_text = route_text.replace(marker, insert + marker, 1)
route_path.write_text(route_text)

# ---------- deposits page ----------
dep_path = Path('app/static/deposits.html')
dep = dep_path.read_text()
dep = dep.replace('styles.css?v=erp-shell-20260414b', 'styles.css?v=erp-shell-20260415a')
dep = dep.replace('.resultmeta{font-size:12px;color:#7d7d7d;}', '.resultmeta{font-size:12px;color:#7d7d7d;}\n    .freshness-note{margin:0 0 12px;padding:10px 12px;border-radius:8px;border:1px solid #dbe3ea;background:#f8fafc;color:#475467;font-size:12px;line-height:1.35;}\n    .freshness-note.is-stale{border-color:#f3c97a;background:#fff7e6;color:#8a5a00;}\n    .freshness-note strong{color:#233443;}')
dep = dep.replace('<div class="resultbar">\n            <div class="resultmeta" id="resultMeta">Loading...</div>\n          </div>', '<div class="freshness-note" id="freshnessNote">Loading deposit freshness…</div>\n          <div class="resultbar">\n            <div class="resultmeta" id="resultMeta">Loading...</div>\n          </div>')
dep = dep.replace('<div>Status</div>', '<div>Status / Order</div>', 1)
dep = dep.replace('const PAGE_SIZE = 50;', 'const PAGE_SIZE = 25;')
dep = dep.replace("function authHeaders() {\n  const token = localStorage.getItem('aj_token');\n  return token ? { 'Authorization': 'Bearer ' + token } : {};\n}\n\n", '')
dep = dep.replace("  return '/admin/deposits?' + params.toString();", "  return '/api/ajapp/deposits?' + params.toString();")
dep = dep.replace("    const resp = await fetch(buildUrl(), { headers: authHeaders(), cache: 'no-store' });", "    const resp = await fetch(buildUrl(), { cache: 'no-store' });")
dep = dep.replace("  const resultMeta = document.getElementById('resultMeta');", "  const resultMeta = document.getElementById('resultMeta');\n  const freshnessNote = document.getElementById('freshnessNote');")
dep = dep.replace("    const deposits = payload.deposits || [];\n    const total = (payload.pagination && payload.pagination.total) || 0;\n    const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));\n\n    resultMeta.textContent = `${total} deposit${total !== 1 ? 's' : ''} — page ${currentPage} of ${totalPages}`;", "    const deposits = payload.deposits || [];\n    const total = (payload.pagination && payload.pagination.total) || 0;\n    const totalPages = Math.max(1, (payload.pagination && payload.pagination.pages) || Math.ceil(total / PAGE_SIZE));\n    const freshness = payload.freshness || {};\n    freshnessNote.classList.toggle('is-stale', !!freshness.stale_likely);\n    freshnessNote.innerHTML = `<strong>Deposit sync truth:</strong> ${freshness.note || 'No freshness note returned.'}`;\n\n    resultMeta.textContent = `${total} deposit${total !== 1 ? 's' : ''} — page ${currentPage} of ${totalPages}`;")
dep = dep.replace("        <div class=\"report-block\">${d.external_gsa_deposit_id || d.id}</div>\n        <div class=\"report-block\">${fmtDate(d.deposit_date)}</div>\n        <div class=\"report-block\">${d.customer_name || ''}</div>\n        <div class=\"report-block\">${(d.payment_type || '').toUpperCase()}</div>\n        <div class=\"report-block\">${fmtAmount(d.deposit_amount)}</div>\n        <div class=\"report-block\">${fmtAmount(d.applied_amount)}</div>\n        <div class=\"report-block\">${fmtAmount(d.balance)}</div>\n        <div class=\"report-block\">${d.applied_to_order || '\\u2014'}</div>", "        <div class=\"report-block\">${d.external_gsa_deposit_id || d.id}<span class=\"muted\">${d.reference_number || ''}</span></div>\n        <div class=\"report-block\">${fmtDate(d.deposit_date)}</div>\n        <div class=\"report-block\">${d.customer_name || ''}</div>\n        <div class=\"report-block\">${(d.payment_type || '').toUpperCase()}</div>\n        <div class=\"report-block\">${fmtAmount(d.deposit_amount)}</div>\n        <div class=\"report-block\">${fmtAmount(d.applied_amount)}</div>\n        <div class=\"report-block\">${fmtAmount(d.balance)}</div>\n        <div class=\"report-block\">${statusBadge(String(d.status || '').toLowerCase())}<span class=\"muted\">${d.applied_to_order || '\\u2014'}</span></div>")
dep = dep.replace("    resultMeta.textContent = 'Error';", "    resultMeta.textContent = 'Error';\n    freshnessNote.classList.add('is-stale');\n    freshnessNote.innerHTML = '<strong>Deposit sync truth:</strong> Unable to load local deposit freshness.';")
dep_path.write_text(dep)

# ---------- payment detail ----------
pay_path = Path('app/static/payment-detail.html')
pay = pay_path.read_text()
pay = pay.replace('styles.css?v=erp-shell-20260414b', 'styles.css?v=erp-shell-20260415a')
pay = pay.replace('.error-state{padding:16px 12px;text-align:center;color:#c0392b;border:1px solid #e6b0aa;border-radius:6px;background:#fdedec;}', '.error-state{padding:16px 12px;text-align:center;color:#c0392b;border:1px solid #e6b0aa;border-radius:6px;background:#fdedec;}\n    .freshness-note{margin:0 0 14px;padding:10px 12px;border-radius:8px;border:1px solid #dbe3ea;background:#f8fafc;color:#475467;font-size:12px;line-height:1.35;}\n    .freshness-note.is-stale{border-color:#f3c97a;background:#fff7e6;color:#8a5a00;}\n    .freshness-note strong{color:#233443;}')
pay = pay.replace('<div class="actionbar">\n          <a class="btn btn-default" href="payments.html"><i class="fa fa-arrow-left"></i> Back to List</a>\n          <a class="btn btn-default" href="#" onclick="window.print();return false;"><i class="fa fa-print"></i> Print</a>\n        </div>', '<div class="actionbar">\n          <a class="btn btn-default" href="payments.html"><i class="fa fa-arrow-left"></i> Back to List</a>\n          <a class="btn btn-default" href="#" onclick="window.print();return false;"><i class="fa fa-print"></i> Print</a>\n        </div>\n        <div class="freshness-note" id="freshnessNote">Loading payment freshness…</div>')
pay = pay.replace("function authHeaders() {\n  const token = localStorage.getItem('aj_token');\n  return token ? { 'Authorization': 'Bearer ' + token } : {};\n}\n\n", '')
pay = pay.replace("const paymentId = params.get('id');", "const paymentId = params.get('id');\nconst freshnessNote = document.getElementById('freshnessNote');")
pay = pay.replace("const resp = await fetch('/admin/payments/' + encodeURIComponent(paymentId), { headers: authHeaders(), cache: 'no-store' });", "const resp = await fetch('/api/ajapp/payments/' + encodeURIComponent(paymentId), { cache: 'no-store' });")
pay = pay.replace("    document.getElementById('metricStatus').textContent = (p.payment_type || '').replace(/_/g, ' ').toUpperCase();", "    document.getElementById('metricStatus').textContent = (p.payment_type || '').replace(/_/g, ' ').toUpperCase();\n    const pf = p.freshness || {};\n    freshnessNote.classList.toggle('is-stale', !!pf.stale_likely);\n    freshnessNote.innerHTML = `<strong>Payment sync truth:</strong> ${pf.note || 'No freshness note returned.'}`;")
pay = pay.replace("    document.getElementById('customerMeta').textContent = '';\n    document.getElementById('customerLink').href = '#';", "    document.getElementById('customerMeta').textContent = p.external_gsa_customer_id ? ('GSA customer #' + p.external_gsa_customer_id) : '';\n    document.getElementById('customerLink').href = p.external_gsa_customer_id ? ('customer-detail.html?id=' + encodeURIComponent(p.external_gsa_customer_id)) : '#';")
pay = pay.replace("    document.getElementById('loadingState').innerHTML = '<div class=\"error-state\">Failed to load payment: ' + err.message + '. <a href=\"payments.html\">Back to list</a></div>';", "    freshnessNote.classList.add('is-stale');\n    freshnessNote.innerHTML = '<strong>Payment sync truth:</strong> Unable to load payment freshness.';\n    document.getElementById('loadingState').innerHTML = '<div class=\"error-state\">Failed to load payment: ' + err.message + '. <a href=\"payments.html\">Back to list</a></div>';" )
pay_path.write_text(pay)

# ---------- credit memo detail ----------
cmd_path = Path('app/static/credit-memo-detail.html')
cmd = cmd_path.read_text()
cmd = cmd.replace('.empty-state{padding:24px 12px;text-align:center;color:#667789;border:1px dashed #dbe3ea;border-radius:6px;background:#f8fafc;}', '.empty-state{padding:24px 12px;text-align:center;color:#667789;border:1px dashed #dbe3ea;border-radius:6px;background:#f8fafc;}\n    .freshness-note{margin:0 0 12px;padding:10px 12px;border-radius:8px;border:1px solid #dbe3ea;background:#f8fafc;color:#475467;font-size:12px;line-height:1.35;}\n    .freshness-note.is-stale{border-color:#f3c97a;background:#fff7e6;color:#8a5a00;}\n    .freshness-note strong{color:#233443;}')
cmd = cmd.replace('<div class="page-heading" style="margin:0 0 14px;padding:0;">\n          <h2 style="margin:0 0 2px;font-size:20px;font-weight:700;color:#233443;" id="memoTitle"></h2>\n          <span style="font-size:11px;color:#667789;" id="memoSubtitle"></span>\n        </div>', '<div class="page-heading" style="margin:0 0 14px;padding:0;">\n          <h2 style="margin:0 0 2px;font-size:20px;font-weight:700;color:#233443;" id="memoTitle"></h2>\n          <span style="font-size:11px;color:#667789;" id="memoSubtitle"></span>\n        </div>\n        <div class="freshness-note" id="freshnessNote">Loading credit memo freshness…</div>')
cmd = re.sub(r'var TOKEN=.*\n', '', cmd, count=1)
cmd = cmd.replace('} else if (!TOKEN) {\n  document.getElementById("loading").style.display = "none";\n  document.getElementById("authError").style.display = "block";\n} else {', '} else {')
cmd = cmd.replace('  fetch("/admin/credit-memos/" + encodeURIComponent(memoId), {\n    headers: {"Authorization": "Bearer " + TOKEN}\n  })', '  fetch("/api/ajapp/credit-memos/" + encodeURIComponent(memoId), {cache:"no-store"})')
cmd = cmd.replace('    document.getElementById("memoTitle").textContent = "Credit Memo " + (cm.credit_memo_number || cm.id.slice(0,8));', '    var mf = cm.freshness || {};\n    var freshnessNote = document.getElementById("freshnessNote");\n    freshnessNote.classList.toggle("is-stale", !!mf.stale_likely);\n    freshnessNote.innerHTML = "<strong>Credit memo sync truth:</strong> " + (mf.note || "No freshness note returned.");\n    document.getElementById("memoTitle").textContent = "Credit Memo " + (cm.credit_memo_number || cm.id.slice(0,8));')
cmd = cmd.replace('      document.getElementById("notFound").style.display = "block";\n      document.getElementById("notFound").innerHTML = \'<i class="fa fa-warning"></i> Error: \' + esc(e.message);', '      document.getElementById("freshnessNote").classList.add("is-stale");\n      document.getElementById("freshnessNote").innerHTML = "<strong>Credit memo sync truth:</strong> Unable to load credit memo freshness.";\n      document.getElementById("notFound").style.display = "block";\n      document.getElementById("notFound").innerHTML = \'<i class="fa fa-warning"></i> Error: \' + esc(e.message);')
cmd_path.write_text(cmd)

# ---------- credit memo new ----------
cmn_path = Path('app/static/credit-memo-new.html')
cmn = cmn_path.read_text()
cmn = cmn.replace('styles.css?v=erp-shell-20260414b', 'styles.css?v=erp-shell-20260415a')
cmn = re.sub(r'var TOKEN=.*\n', '', cmn, count=1)
cmn = cmn.replace('if (!TOKEN) {\n  document.getElementById("formContainer").style.display = "none";\n  document.getElementById("authError").style.display = "block";\n}\n\n', '')
cmn = cmn.replace('<div class="alert alert-info" id="alertBox" style="display:none;"></div>', '<div class="alert alert-info" id="alertBox" style="display:none;"></div>\n              <div class="alert alert-info" style="display:block;">Credit memo creation goes through the AJ App gateway. Browser-side GSA credentials are not used on this page.</div>')
cmn = cmn.replace('  fetch("/admin/credit-memos", {', '  fetch("/api/ajapp/credit-memos/create", {')
cmn = cmn.replace('    headers: {\n      "Authorization": "Bearer " + TOKEN,\n      "Content-Type": "application/json"\n    },', '    headers: ajappAuthHeaders({"Content-Type": "application/json"}),')
cmn_path.write_text(cmn)
PY2
python3 -m py_compile app/routes/ajapp_proxy.py
"""
res = subprocess.run(['ssh','vps-dnaerp',remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
