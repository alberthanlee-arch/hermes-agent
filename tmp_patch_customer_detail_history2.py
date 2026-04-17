import subprocess

remote_script = r'''set -e
cd /srv/dna-erp
cp app/static/customer-detail.html app/static/customer-detail.html.bak-customer-history-fix2-$(date +%Y%m%d%H%M%S)
python3 - <<'PY2'
from pathlib import Path
p = Path('app/static/customer-detail.html')
text = p.read_text()
old = """    // Load orders and invoices for this customer
    document.getElementById('actionBar').style.display = '';
    document.getElementById('createOrderLink').href = 'create-order.html?customer_id=' + encodeURIComponent(customerId);
    document.getElementById('createInvoiceLink').href = 'create-invoice.html?customer_id=' + encodeURIComponent(customerId);
    document.getElementById('orderHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';
    document.getElementById('invoiceHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';
    loadOrders(customerId, customerName);
    loadInvoices(customerId);
    loadCreditCards(customerId);
    loadProducts(customerId);
    loadAllPayments(customerId);
"""
new = """    // Load orders and invoices for this customer
    document.getElementById('actionBar').style.display = '';
    document.getElementById('createOrderLink').href = 'create-order.html?customer_id=' + encodeURIComponent(customerId);
    document.getElementById('createInvoiceLink').href = 'create-invoice.html?customer_id=' + encodeURIComponent(customerId);
    document.getElementById('orderHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';
    document.getElementById('invoiceHistoryBody').innerHTML = '<tr><td colspan=\"4\" class=\"text-muted\">Loading...</td></tr>';
    await Promise.allSettled([
      loadOrders(customerId, customerName),
      loadInvoices(customerId),
      loadCreditCards(customerId),
      loadProducts(customerId),
      loadAllPayments(customerId),
    ]);
"""
if old not in text:
    raise SystemExit('expected loader block not found')
text = text.replace(old, new, 1)
p.write_text(text)
PY2
'''
res = subprocess.run(['ssh','vps-dnaerp',remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
