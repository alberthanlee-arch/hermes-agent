import subprocess

remote_script = r"""set -e
cd /srv/dna-erp
python3 - <<'PY2'
from pathlib import Path
import re
for path in ['app/static/purchase-orders.html','app/static/purchase-order-detail.html']:
    p = Path(path)
    text = p.read_text()
    text = re.sub(r"const AUTH=.*?\n", "", text, count=1)
    p.write_text(text)

# Add visible sync truth notes where missing
anchors = {
    'app/static/accounting-reports.html': ('<div class="wrapper wrapper-content">', '<div class="wrapper wrapper-content"><div class="resultmeta" style="margin-bottom:10px;">Sync truth: accounting reports use AJ App proxy reads, not browser-side admin credentials.</div>'),
    'app/static/purchase-orders.html': ('<div class="ibox-content">', '<div class="ibox-content"><div class="resultmeta" style="margin-bottom:10px;">Sync truth: purchase orders read through AJ App proxy; freshness is not yet explicitly exposed for this route.</div>'),
    'app/static/purchase-order-detail.html': ('<div class="detail-shell">', '<div class="detail-shell"><div style="font-size:12px;color:#667789;margin-bottom:8px;">Sync truth: purchase order detail reads through AJ App proxy; explicit freshness is not yet exposed for this route.</div>'),
    'app/static/sales-order-detail.html': ('<div class="ibox-content">', '<div class="ibox-content"><div style="font-size:12px;color:#667789;margin-bottom:10px;">Sync truth: sales-order detail uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div>'),
    'app/static/product-detail.html': ('<div id="content" style="display:none;">', '<div id="content" style="display:none;"><div style="font-size:12px;color:#667789;margin-bottom:10px;">Sync truth: product detail uses AJ App proxy reads. Explicit freshness metadata is not yet exposed on this route.</div>'),
    'app/static/credit-memo-new.html': ('<div class="alert alert-info" style="display:block;">Credit memo creation goes through the AJ App gateway. Browser-side GSA credentials are not used on this page.</div>', '<div class="alert alert-info" style="display:block;">Credit memo creation goes through the AJ App gateway. Browser-side GSA credentials are not used on this page.</div><div class="alert alert-info" style="display:block;">Sync truth: credit memo creation is routed through AJ App proxy create, not browser-side admin routes.</div>'),
}
for path, (old, new) in anchors.items():
    p = Path(path)
    text = p.read_text()
    if 'Sync truth:' not in text:
        if old not in text:
            raise SystemExit(f'missing anchor for {path}')
        text = text.replace(old, new, 1)
        p.write_text(text)
PY2
"""
res = subprocess.run(['ssh','vps-dnaerp',remote_script], text=True, capture_output=True)
print(res.stdout)
print(res.stderr)
raise SystemExit(res.returncode)
