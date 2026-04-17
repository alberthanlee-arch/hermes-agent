import subprocess

remote_script = r"""set -e
cd /srv/dna-erp
cp app/static/customer-detail.html app/static/customer-detail.html.bak-customer-history-fix-$(date +%Y%m%d%H%M%S)
python3 - <<'PY2'
from pathlib import Path
p = Path('app/static/customer-detail.html')
text = p.read_text()
text = text.replace("const recentRows = orders.slice(0, 10).map(o => `<tr><td>${esc(o.so_number || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount || o.grand_total))}</td></tr>`).join('');", "const recentRows = orders.slice(0, 10).map(o => `<tr><td>${esc(o.so_number || o.order_number || o.id || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount || o.grand_total || o.total))}</td></tr>`).join('');")
text = text.replace("const allRows = orders.map(o => `<tr><td>${esc(o.so_number || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount || o.grand_total))}</td><td>${esc(o.ship_method || '')}</td></tr>`).join('');", "const allRows = orders.map(o => `<tr><td>${esc(o.so_number || o.order_number || o.id || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount || o.grand_total || o.total))}</td><td>${esc(o.ship_method || o.ship_date || '')}</td></tr>`).join('');")
text = text.replace("const totalOrders = orders.reduce((s, o) => s + Number(o.total_amount || o.grand_total || 0), 0);", "const totalOrders = orders.reduce((s, o) => s + Number(o.total_amount || o.grand_total || o.total || 0), 0);")
text = text.replace("const rows = orders.slice(0, 10).map(o => `<tr><td>${esc(o.so_number || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount))}</td></tr>`).join('');", "const rows = orders.slice(0, 10).map(o => `<tr><td>${esc(o.so_number || o.order_number || o.id || '')}</td><td>${esc(fmtDate(o.order_date))}</td><td><span class=\"label label-default\">${esc(o.workflow_status || o.status || '')}</span></td><td>${esc(money(o.total_amount || o.total || 0))}</td></tr>`).join('');")
# make initial panes truthful immediately before async resolves
text = text.replace("loadOrders(customerId, customerName);\n    loadInvoices(customerId);", "document.getElementById('orderHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';\n    document.getElementById('invoiceHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';\n    loadOrders(customerId, customerName);\n    loadInvoices(customerId);")
p.write_text(text)
PY2
"""
res = subprocess.run(['ssh','vps-dnaerp',remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
