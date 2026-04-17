import base64
import subprocess

remote_script = r'''set -e
cd /srv/dna-erp
stamp=$(date +%Y%m%d%H%M%S)
cp app/routes/ajapp_proxy.py app/routes/ajapp_proxy.py.bak-ajapp-payments-hardening-$stamp
cp app/static/payments.html app/static/payments.html.bak-ajapp-payments-hardening-$stamp
python3 - <<'PY2'
from pathlib import Path
route_path = Path('app/routes/ajapp_proxy.py')
route_text = route_path.read_text()
marker = '# ---------------------------------------------------------------------------\n# Customer-scoped payments — reads from local ERP DB\n# ---------------------------------------------------------------------------\n'
if '/payments", methods=["GET"]' not in route_text:
    insert = """# ---------------------------------------------------------------------------
# Payments proxy — reads from local ERP DB and exposes freshness truth
# ---------------------------------------------------------------------------

@ajapp_proxy_bp.route(\"/payments\", methods=[\"GET\"])
def proxy_payment_list():
    from datetime import date
    from app import db
    from app.models.payment import Payment

    page = max(1, request.args.get(\"page\", 1, type=int))
    per_page = min(200, max(1, request.args.get(\"per_page\", 25, type=int)))
    search = (request.args.get(\"q\") or request.args.get(\"search\") or \"\").strip()
    payment_type = (request.args.get(\"payment_type\") or request.args.get(\"method\") or \"\").strip()
    date_start = (request.args.get(\"date_start\") or \"\").strip()
    date_end = (request.args.get(\"date_end\") or \"\").strip()

    query = Payment.query
    if search:
        like = f\"%{search}%\"
        query = query.filter(
            db.or_(
                Payment.customer_name.ilike(like),
                Payment.invoice_number.ilike(like),
                Payment.check_number.ilike(like),
                db.cast(Payment.external_gsa_payment_id, db.String).ilike(like),
            )
        )
    if payment_type:
        query = query.filter(Payment.payment_type.ilike(payment_type))
    if date_start:
        try:
            query = query.filter(Payment.payment_date >= date.fromisoformat(date_start))
        except ValueError:
            pass
    if date_end:
        try:
            query = query.filter(Payment.payment_date <= date.fromisoformat(date_end))
        except ValueError:
            pass

    freshness_total, max_payment_date, max_last_synced_at, max_created_at = db.session.query(
        db.func.count(Payment.id),
        db.func.max(Payment.payment_date),
        db.func.max(Payment.last_synced_at),
        db.func.max(Payment.created_at),
    ).one()

    total = query.count()
    payments = (
        query.order_by(Payment.payment_date.desc(), Payment.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    rows = []
    for p in payments:
        rows.append({
            \"id\": p.id,
            \"external_gsa_payment_id\": p.external_gsa_payment_id,
            \"check_number\": p.check_number,
            \"payment_type\": p.payment_type,
            \"payment_date\": p.payment_date.isoformat() if p.payment_date else None,
            \"payment_amount\": float(p.payment_amount) if p.payment_amount else 0.0,
            \"credit_amount\": float(p.credit_amount) if p.credit_amount else 0.0,
            \"actual_paid\": float(p.actual_paid) if p.actual_paid else 0.0,
            \"invoice_amount\": float(p.invoice_amount) if p.invoice_amount else 0.0,
            \"invoice_number\": p.invoice_number,
            \"customer_name\": p.customer_name,
            \"memo\": p.memo,
            \"sync_source\": p.sync_source,
            \"last_synced_at\": p.last_synced_at.isoformat() if p.last_synced_at else None,
            \"created_at\": p.created_at.isoformat() if p.created_at else None,
        })

    days_behind = None
    note = 'No local payment sync timestamps found yet.'
    stale_likely = True
    if max_payment_date:
        days_behind = (date.today() - max_payment_date).days
        stale_likely = days_behind >= 1
        if stale_likely:
            note = f'Local AJ App payments only run through {max_payment_date.isoformat()}; this surface may be stale until payment sync catches up.'
        else:
            note = f'Local AJ App payments are populated through {max_payment_date.isoformat()}.'

    return jsonify({
        \"ok\": True,
        \"payments\": rows,
        \"pagination\": {
            \"page\": page,
            \"per_page\": per_page,
            \"total\": total,
            \"pages\": max(1, (total + per_page - 1) // per_page),
        },
        \"freshness\": {
            \"source\": \"local-payment-sync\",
            \"local_total_payments\": freshness_total,
            \"max_payment_date\": max_payment_date.isoformat() if max_payment_date else None,
            \"max_last_synced_at\": max_last_synced_at.isoformat() if max_last_synced_at else None,
            \"max_record_created_at\": max_created_at.isoformat() if max_created_at else None,
            \"local_days_behind\": days_behind,
            \"stale_likely\": stale_likely,
            \"note\": note,
        },
    })


"""
    if marker not in route_text:
        raise SystemExit('customer payments marker not found in ajapp_proxy.py')
    route_text = route_text.replace(marker, insert + marker, 1)
    route_path.write_text(route_text)

page_path = Path('app/static/payments.html')
page_text = page_path.read_text()
replacements = [
    ('<link rel="stylesheet" href="styles.css?v=erp-shell-20260414b">', '<link rel="stylesheet" href="styles.css?v=erp-shell-20260415a">'),
    ('.searchrow{display:grid;grid-template-columns:170px 220px minmax(260px,1fr) 150px 90px;gap:8px;align-items:center;margin-bottom:10px;}', '.searchrow{display:grid;grid-template-columns:170px minmax(280px,1fr) 170px 90px;gap:8px;align-items:center;margin-bottom:10px;}\n    .freshness-note{margin:0 0 12px;padding:10px 12px;border-radius:8px;border:1px solid #dbe3ea;background:#f8fafc;color:#475467;font-size:12px;line-height:1.35;}\n    .freshness-note.is-stale{border-color:#f3c97a;background:#fff7e6;color:#8a5a00;}\n    .freshness-note strong{color:#233443;}'),
    ('            <select class="form-control" id="statusFilter">\n              <option value="">All Statuses</option>\n              <option value="pending">Pending</option>\n              <option value="applied">Applied</option>\n              <option value="partially_applied">Partially Applied</option>\n              <option value="voided">Voided</option>\n            </select>\n            <input class="form-control" id="searchInput" placeholder="Search by payment #, customer, or reference...">\n            <input class="form-control" id="dateFrom" type="date" title="From date">', '            <input class="form-control" id="searchInput" placeholder="Search by payment #, customer, invoice, or reference...">\n            <input class="form-control" id="dateFrom" type="date" title="From date">'),
    ('          <div class="resultbar">\n            <div class="resultmeta" id="resultMeta">Loading...</div>\n            <div class="resultmeta" id="filterMeta"></div>\n          </div>', '          <div class="freshness-note" id="freshnessNote">Loading payment freshness…</div>\n          <div class="resultbar">\n            <div class="resultmeta" id="resultMeta">Loading...</div>\n            <div class="resultmeta" id="filterMeta"></div>\n          </div>'),
    ('const PAGE_SIZE = 50;', 'const PAGE_SIZE = 25;'),
    ("const statusFilter = document.getElementById('statusFilter');\n", ''),
    ("const resultMeta = document.getElementById('resultMeta');\n", "const resultMeta = document.getElementById('resultMeta');\nconst filterMeta = document.getElementById('filterMeta');\nconst freshnessNote = document.getElementById('freshnessNote');\n"),
    ("function authHeaders() {\n  const token = localStorage.getItem('aj_token');\n  return token ? { 'Authorization': 'Bearer ' + token } : {};\n}\n\n", ''),
    ("  return '/admin/payments?' + params.toString();", "  return '/api/ajapp/payments?' + params.toString();"),
    ("    const resp = await fetch(buildUrl(), { headers: authHeaders(), cache: 'no-store' });", "    const resp = await fetch(buildUrl(), { cache: 'no-store' });"),
    ("    const payload = await resp.json();\n    const payments = payload.payments || [];\n    totalPayments = (payload.pagination && payload.pagination.total) || 0;\n    totalPages = Math.max(1, Math.ceil(totalPayments / PAGE_SIZE));\n\n    resultMeta.textContent = `${totalPayments} payment${totalPayments !== 1 ? 's' : ''} — page ${currentPage} of ${totalPages}`;", "    const payload = await resp.json();\n    const payments = payload.payments || [];\n    totalPayments = (payload.pagination && payload.pagination.total) || 0;\n    totalPages = Math.max(1, (payload.pagination && payload.pagination.pages) || Math.ceil(totalPayments / PAGE_SIZE));\n    const freshness = payload.freshness || {};\n    const staleLikely = !!freshness.stale_likely;\n    freshnessNote.classList.toggle('is-stale', staleLikely);\n    freshnessNote.innerHTML = `<strong>Payment sync truth:</strong> ${freshness.note || 'No freshness note returned.'}`;\n\n    resultMeta.textContent = `${totalPayments} payment${totalPayments !== 1 ? 's' : ''} — page ${currentPage} of ${totalPages}`;\n    filterMeta.textContent = [methodFilter.value ? `Method: ${methodFilter.value}` : 'Method: all', dateFrom.value ? `From: ${dateFrom.value}` : 'From: any'].join(' · ');"),
    ('        <div class="report-block"><a href="payment-detail.html?id=${encodeURIComponent(p.id)}">${p.check_number || p.invoice_number || p.id}</a></div>', '        <div class="report-block"><a href="payment-detail.html?id=${encodeURIComponent(p.id)}">${p.check_number || p.invoice_number || p.external_gsa_payment_id || p.id}</a><span class="muted">GSA ${p.external_gsa_payment_id || "local-only"}</span></div>'),
    ('        <div class="report-block">${p.check_number || ""}<span class="muted">${(p.payment_type || "").replace(/_/g,\' \' )}</span></div>', '        <div class="report-block">${p.invoice_number || p.check_number || ""}<span class="muted">${p.last_synced_at ? ("Last synced " + fmtDate(p.last_synced_at)) : ((p.payment_type || "").replace(/_/g," "))}</span></div>'),
    ("    resultMeta.textContent = 'Error';", "    resultMeta.textContent = 'Error';\n    freshnessNote.classList.add('is-stale');\n    freshnessNote.innerHTML = '<strong>Payment sync truth:</strong> Unable to load local payment freshness.';\n    filterMeta.textContent = '';"),
    ("statusFilter.addEventListener('change', () => { currentPage = 1; fetchPayments(); });\n", ''),
]
for old, new in replacements:
    if old not in page_text:
        raise SystemExit(f'missing expected payments.html snippet: {old[:80]!r}')
    page_text = page_text.replace(old, new, 1)
page_path.write_text(page_text)
PY2
python3 -m py_compile app/routes/ajapp_proxy.py
systemctl restart dna-erp.service
systemctl is-active dna-erp.service
'''

res = subprocess.run(['ssh', 'vps-admin', remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
