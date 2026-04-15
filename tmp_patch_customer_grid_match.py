from pathlib import Path
from datetime import datetime

stamp = datetime.now().strftime('%Y%m%d%H%M%S')
html = Path('/srv/dna-erp/app/static/customers.html')
text = html.read_text()
html.with_name(f'{html.name}.bak-gridmatch-{stamp}').write_text(text)

old = """    .report-head{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:6px;background:#f7f9fc;color:#667789;font-size:10px;text-transform:uppercase;letter-spacing:.04em;padding:7px 10px;border-bottom:1px solid #dbe3ea;font-weight:700;}
    .report-row{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:8px;padding:10px 12px;border-bottom:1px solid #edf2f7;align-items:start;}
"""
new = """    .report-head{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:6px;background:#f7f9fc;color:#667789;font-size:10px;text-transform:uppercase;letter-spacing:.04em;padding:7px 10px;border-bottom:1px solid #dbe3ea;font-weight:700;}
    .report-row{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:6px;padding:10px 10px;border-bottom:1px solid #edf2f7;align-items:start;}
"""
if old not in text:
    raise SystemExit('grid anchor not found')
text = text.replace(old, new, 1)
html.write_text(text)
print(f'patched {html}')
