import subprocess

remote_script = r"""set -e
cd /srv/dna-erp
stamp=$(date +%Y%m%d%H%M%S)
for f in app/static/accounting-reports.html app/static/customer-detail.html app/static/purchase-orders.html app/static/purchase-order-detail.html app/static/customers.html app/static/invoice.html app/static/products.html app/static/sales-order.html app/static/sales-order-detail.html app/static/product-detail.html; do
  cp "$f" "$f.bak-ajapp-round3-$stamp"
done
python3 - <<'PY2'
from pathlib import Path

def patch(path, pairs):
    p = Path(path)
    text = p.read_text()
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f'missing snippet in {path}: {old[:80]!r}')
        text = text.replace(old, new, 1)
    p.write_text(text)

# accounting reports
patch('app/static/accounting-reports.html', [
    ('return fetch(url, {headers:{"Authorization":"Bearer "+TOKEN}})', 'return fetch(url, {cache:"no-store"})'),
    ('var url = "/admin/payments?page=" + currentPage + "&per_page=" + perPage;', 'var url = "/api/ajapp/payments?page=" + currentPage + "&per_page=" + perPage;'),
    ('var url = "/admin/deposits?page=" + currentPage + "&per_page=" + perPage;', 'var url = "/api/ajapp/deposits?page=" + currentPage + "&per_page=" + perPage;'),
    ('var url = "/admin/credit-memos?page=" + currentPage + "&per_page=" + perPage;', 'var url = "/api/ajapp/credit-memos?page=" + currentPage + "&per_page=" + perPage;'),
    ('var TOKEN=', 'var REPORTS_GATEWAY_NOTE = '),
])
# clean the broken TOKEN/opening line by direct small rewrite
arp = Path('app/static/accounting-reports.html')
text = arp.read_text()
text = text.replace("var REPORTS_GATEWAY_NOTE =localS...n\");\n", "var REPORTS_GATEWAY_NOTE = 'Accounting reports are served through AJ App proxy routes. Freshness follows the underlying list routes.';\n")
text = text.replace('<div class="resultbar">', '<div class="resultbar"><div class="resultmeta">Sync truth: accounting reports use AJ App proxy reads, not browser-side admin credentials.</div></div><div class="resultbar">', 1)
arp.write_text(text)

# customer detail
patch('app/static/customer-detail.html', [
    ("function authHeaders() {\n  const token = localStorage.getItem('aj_token');\n  return token ? { 'Authorization': 'Bearer ' + token } : {};\n}\n\n", ''),
    ("const resp = await fetch('/admin/customers/create', {\n      method: 'POST',\n      headers: { ...authHeaders(), 'Content-Type': 'application/json' },", "const resp = await fetch('/api/ajapp/customer/create', {\n      method: 'POST',\n      headers: ajappAuthHeaders({ 'Content-Type': 'application/json' }),"),
    ("const resp = await fetch(path, { method: 'PATCH', headers: { ...authHeaders(), 'Content-Type': 'application/json' }, body: JSON.stringify(body) });", "const resp = await fetch(path, { method: 'PUT', headers: ajappAuthHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) });"),
    ("const resp = await fetch(path, { method: 'POST', headers: { ...authHeaders(), 'Content-Type': 'application/json' }, body: JSON.stringify(body) });", "const resp = await fetch(path, { method: 'POST', headers: ajappAuthHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) });"),
    ("const resp = await fetch(path, { method: 'DELETE', headers: authHeaders() });", "const resp = await fetch(path, { method: 'DELETE', headers: ajappAuthHeaders() });"),
    ("await apiPatch('/admin/customers/' + customerLocalId, body);", "await apiPatch('/api/ajapp/customer/' + customerId + '/info', body);"),
    ("const resp = await fetch('/admin/properties/' + key, { headers: authHeaders(), cache: 'no-store' });\n    if (!resp.ok) return [];\n    const data = await resp.json();\n    const items = (data.items || []).filter(i => i.is_active !== false).map(i => i.value || i.label || i.name);\n    dictCache[key] = items;\n    return items;", "dictCache[key] = [];\n    return [];"),
    ("await apiPatch('/admin/customers/' + customerLocalId + '/contacts/' + contactId, body);", "await apiPatch('/api/ajapp/customer/' + customerId + '/contact/' + contactId, body);"),
    ("await apiDelete('/admin/customers/' + customerLocalId + '/contacts/' + contactId);", "await apiDelete('/api/ajapp/customer/' + customerId + '/contact/' + contactId);"),
    ("await apiPost('/admin/customers/' + customerLocalId + '/contacts', body);", "await apiPost('/api/ajapp/customer/' + customerId + '/contact', body);"),
    ("await apiPatch('/admin/customers/' + customerLocalId + '/addresses/' + addrId, body);", "await apiPatch('/api/ajapp/customer/' + customerId + '/address/' + addrId, body);"),
    ("await apiDelete('/admin/customers/' + customerLocalId + '/addresses/' + addrId);", "await apiDelete('/api/ajapp/customer/' + customerId + '/address/' + addrId);"),
    ("await apiPost('/admin/customers/' + customerLocalId + '/addresses', body);", "await apiPost('/api/ajapp/customer/' + customerId + '/address', body);"),
])
cd = Path('app/static/customer-detail.html')
text = cd.read_text()
text = text.replace("const customerSlug = params.get('customer') || '';\nconst isCreateMode = params.get('mode') === 'create';\n", "const customerSlug = params.get('customer') || '';\nconst isCreateMode = params.get('mode') === 'create';\nconst freshnessBannerText = document.getElementById('miniCustomerFlags');\n")
text = text.replace("document.getElementById('heroCode').textContent = customer.code || customerId;\n", "document.getElementById('heroCode').textContent = customer.code || customerId;\n    if (freshnessBannerText) freshnessBannerText.textContent = 'Sync truth: customer detail and edits now go through AJ App proxy routes. Child history may still be partial by local sync coverage.';\n")
cd.write_text(text)

# purchase orders list
patch('app/static/purchase-orders.html', [
    ("const TOKEN=***\nconst AUTH=*** ? {'Authorization': 'Bearer ' + TOKEN} : {};\n", ''),
    ("const r = await fetch('/admin/purchase-orders/stats', {headers: AUTH});", "const r = await fetch('/api/ajapp/purchase-orders?page=1&per_page=1', {cache:'no-store'});"),
    ("document.getElementById('statTotal').textContent = d.total_purchase_orders || 0;\n    document.getElementById('statValue').textContent = money(d.total_value);\n    document.getElementById('statUnits').textContent = (d.total_units_ordered||0).toLocaleString();\n    document.getElementById('statRecv').textContent = (d.total_units_received||0).toLocaleString();\n    document.getElementById('statVendors').textContent = d.vendor_count || 0;", "const items = d.purchase_orders || d.items || [];\n    const pg = d.pagination || {};\n    document.getElementById('statTotal').textContent = pg.total || d.total || 0;\n    document.getElementById('statValue').textContent = 'Proxy lane';\n    document.getElementById('statUnits').textContent = '—';\n    document.getElementById('statRecv').textContent = '—';\n    document.getElementById('statVendors').textContent = items.length ? 'sample' : '0';"),
    ("const resp = await fetch('/admin/purchase-orders?' + params.toString(), {headers: AUTH});", "const resp = await fetch('/api/ajapp/purchase-orders?' + params.toString(), {cache:'no-store'});"),
    ("if(resp.status === 401){ document.getElementById('poBody').innerHTML = '<tr><td colspan=\"10\" style=\"color:#ed5565\">Authentication required. Please <a href=\"/auth/login\">log in</a>.</td></tr>'; return; }\n    const data = await resp.json();\n    const pos = data.purchase_orders || [];\n    const pg = data.pagination || {};", "const data = await resp.json();\n    const pos = data.purchase_orders || data.items || [];\n    const pg = data.pagination || { total: data.total || 0, page: data.page || 1, pages: data.pages || 1 };"),
])
po = Path('app/static/purchase-orders.html')
text = po.read_text()
text = text.replace('<div class="table-meta"><span id="poCount">0</span> purchase orders</div>', '<div class="table-meta"><span id="poCount">0</span> purchase orders · Sync truth: purchase orders read through AJ App proxy; freshness is not yet explicitly exposed for this route.</div>')
po.write_text(text)

# purchase order detail
patch('app/static/purchase-order-detail.html', [
    ("const TOKEN=***\nconst AUTH=*** ? {'Authorization': 'Bearer ' + TOKEN} : {};\n", ''),
    ("const resp = await fetch('/admin/purchase-orders/' + encodeURIComponent(poId), {headers: AUTH});\n    if(resp.status === 401){ document.getElementById('loadingMsg').innerHTML = '<span style=\"color:#ed5565\">Authentication required. <a href=\"/auth/login\">Log in</a>.</span>'; return; }", "const resp = await fetch('/api/ajapp/purchase-orders/' + encodeURIComponent(poId), {cache:'no-store'});"),
])
pod = Path('app/static/purchase-order-detail.html')
text = pod.read_text()
text = text.replace('<div class="page-head">', '<div class="page-head"><div style="font-size:12px;color:#667789;margin-bottom:8px;">Sync truth: purchase order detail reads through AJ App proxy; explicit freshness is not yet exposed for this route.</div>')
pod.write_text(text)

# generic freshness banners for safe pages
banner_map = {
    'app/static/customers.html': ('<div class="resultbar">', '<div class="resultbar"><div class="resultmeta">Sync truth: customers list uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div></div><div class="resultbar">'),
    'app/static/invoice.html': ('<div class="resultbar">', '<div class="resultbar"><div class="resultmeta">Sync truth: invoices list uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div></div><div class="resultbar">'),
    'app/static/products.html': ('<div class="resultbar">', '<div class="resultbar"><div class="resultmeta">Sync truth: product list uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div></div><div class="resultbar">'),
    'app/static/sales-order.html': ('<div class="resultbar">', '<div class="resultbar"><div class="resultmeta">Sync truth: sales orders list uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div></div><div class="resultbar">'),
    'app/static/sales-order-detail.html': ('<div class="content-shell">', '<div class="content-shell"><div style="font-size:12px;color:#667789;margin-bottom:10px;">Sync truth: sales-order detail uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div>'),
    'app/static/product-detail.html': ('<div class="page-heading">', '<div class="page-heading"><div style="font-size:12px;color:#667789;margin-bottom:10px;">Sync truth: product detail uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div>'),
}
for path, (old, new) in banner_map.items():
    p = Path(path)
    text = p.read_text()
    if 'Sync truth:' not in text:
        if old not in text:
            raise SystemExit(f'missing banner anchor in {path}')
        text = text.replace(old, new, 1)
        p.write_text(text)
PY2
"""
res = subprocess.run(['ssh','vps-dnaerp',remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
