from pathlib import Path
from datetime import datetime

stamp = datetime.now().strftime('%Y%m%d%H%M%S')
html = Path('/srv/dna-erp/app/static/customers.html')
text = html.read_text()
html.with_name(f'{html.name}.bak-centering-{stamp}').write_text(text)

old_css = """    .report-block{font-size:10.75px;color:#d7dee7;line-height:1.18;font-weight:500;}
    .report-block .muted{display:block;color:#8e9bad;font-size:9.75px;font-weight:400;}
    .report-center{text-align:center;justify-self:center;align-self:center;min-width:72px;}
    .report-last{font-size:10.5px;line-height:1.18;}
"""
new_css = """    .report-block{font-size:10.75px;color:#d7dee7;line-height:1.18;font-weight:500;}
    .report-block .muted{display:block;color:#8e9bad;font-size:9.75px;font-weight:400;}
    .report-center{display:flex;align-items:center;justify-content:center;justify-self:stretch;align-self:stretch;width:100%;min-width:0;text-align:center;}
    .report-head .center-col{text-align:center;}
    .report-last{font-size:10.5px;line-height:1.18;}
"""
if old_css not in text:
    raise SystemExit('css anchor not found')
text = text.replace(old_css, new_css, 1)

old_heads = """              <div>Status</div>
              <div>Tier</div>
              <div>Lifetime</div>
              <div>YTD</div>
              <div>Pending</div>
"""
new_heads = """              <div class=\"center-col\">Status</div>
              <div class=\"center-col\">Tier</div>
              <div class=\"center-col\">Lifetime</div>
              <div class=\"center-col\">YTD</div>
              <div class=\"center-col\">Pending</div>
"""
if old_heads not in text:
    raise SystemExit('header anchor not found')
text = text.replace(old_heads, new_heads, 1)

html.write_text(text)
print(f'patched {html}')
