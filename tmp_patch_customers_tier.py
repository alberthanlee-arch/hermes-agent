from pathlib import Path
from datetime import datetime

stamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
proxy = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
html = Path('/srv/dna-erp/app/static/customers.html')
proxy_text = proxy.read_text()
html_text = html.read_text()

proxy_backup = proxy.with_name(f'{proxy.name}.bak-tier-column-{stamp}')
html_backup = html.with_name(f'{html.name}.bak-tier-column-{stamp}')
proxy_backup.write_text(proxy_text)
html_backup.write_text(html_text)

old_proxy = """    from datetime import date
    from app.models.invoice import Invoice
    from app import db as _db

    customer_ids = []
"""
new_proxy = """    from datetime import date
    from app.models.invoice import Invoice
    from app.models.customer import CustomerAccount
    from app import db as _db

    customer_ids = []
"""
if old_proxy not in proxy_text:
    raise SystemExit('proxy import anchor not found')
proxy_text = proxy_text.replace(old_proxy, new_proxy, 1)

old_proxy2 = """    lifetime_totals = {}
    ytd_totals = {}
    if customer_ids:
"""
new_proxy2 = """    lifetime_totals = {}
    ytd_totals = {}
    tier_lookup = {}
    if customer_ids:
        tier_rows = (
            _db.session.query(
                CustomerAccount.external_gsa_customer_id,
                CustomerAccount.customer_tier_level,
            )
            .filter(CustomerAccount.external_gsa_customer_id.in_(customer_ids))
            .all()
        )
        tiers = _get_tier_map()
        tier_lookup = {
            int(cid): {
                'tier_level_id': int(tier_id) if tier_id is not None else None,
                'tier_level_name': tiers.get(tier_id) or (f'Tier {tier_id}' if tier_id is not None else ''),
            }
            for cid, tier_id in tier_rows if cid is not None
        }

"""
if old_proxy2 not in proxy_text:
    raise SystemExit('proxy totals anchor not found')
proxy_text = proxy_text.replace(old_proxy2, new_proxy2, 1)

old_proxy3 = """            \"city\": c[\"city\"], \"state\": c[\"state\"], \"url\": c.get(\"url\", \"\"),
            \"lifetime_purchases\": lifetime_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
            \"ytd_purchases\": ytd_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
        } for c in page_results],
"""
new_proxy3 = """            \"city\": c[\"city\"], \"state\": c[\"state\"], \"url\": c.get(\"url\", \"\"),
            \"tier_level_id\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_id\") if str(c.get(\"id\", \"\")).isdigit() else None,
            \"tier_level_name\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_name\", \"\") if str(c.get(\"id\", \"\")).isdigit() else \"\",
            \"lifetime_purchases\": lifetime_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
            \"ytd_purchases\": ytd_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
        } for c in page_results],
"""
if old_proxy3 not in proxy_text:
    raise SystemExit('proxy payload anchor not found')
proxy_text = proxy_text.replace(old_proxy3, new_proxy3, 1)

old_html1 = """    .report-head{display:grid;grid-template-columns:minmax(260px,1.35fr) 150px 80px 120px 120px 60px 130px 44px;gap:6px;background:#f7f9fc;color:#667789;font-size:10px;text-transform:uppercase;letter-spacing:.04em;padding:7px 10px;border-bottom:1px solid #dbe3ea;font-weight:700;}
    .report-row{display:grid;grid-template-columns:minmax(260px,1.35fr) 150px 80px 120px 120px 60px 130px 44px;gap:8px;padding:10px 12px;border-bottom:1px solid #edf2f7;align-items:start;}
"""
new_html1 = """    .report-head{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:6px;background:#f7f9fc;color:#667789;font-size:10px;text-transform:uppercase;letter-spacing:.04em;padding:7px 10px;border-bottom:1px solid #dbe3ea;font-weight:700;}
    .report-row{display:grid;grid-template-columns:minmax(240px,1.3fr) 140px 72px 110px 120px 120px 56px 120px 44px;gap:8px;padding:10px 12px;border-bottom:1px solid #edf2f7;align-items:start;}
"""
if old_html1 not in html_text:
    raise SystemExit('html grid anchor not found')
html_text = html_text.replace(old_html1, new_html1, 1)

old_html2 = """              <div>Status</div>
              <div>Lifetime Purchases</div>
              <div>YTD Purchases</div>
              <div>Pending</div>
"""
new_html2 = """              <div>Status</div>
              <div>Customer Tier</div>
              <div>Lifetime Purchases</div>
              <div>YTD Purchases</div>
              <div>Pending</div>
"""
if old_html2 not in html_text:
    raise SystemExit('html header anchor not found')
html_text = html_text.replace(old_html2, new_html2, 1)

old_html3 = """function money(val){
  const num = Number(val || 0);
  return `$${num.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
}
function render(){
"""
new_html3 = """function money(val){
  const num = Number(val || 0);
  return `$${num.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
}
function tierLabel(customer){
  const raw = String(customer.tier_level_name || '').trim();
  if(!raw) return {short:'—', full:'No tier'};
  const short = (raw.match(/\bT\d+\b/i)?.[0] || raw.replace(/\s*-.*$/, '').trim() || raw).toUpperCase();
  return {short, full:raw};
}
function render(){
"""
if old_html3 not in html_text:
    raise SystemExit('html function anchor not found')
html_text = html_text.replace(old_html3, new_html3, 1)

old_html4 = """    const address = deriveAddressLine(customerName, rawAddress);
    const link = detailHref(c);
    return `
"""
new_html4 = """    const address = deriveAddressLine(customerName, rawAddress);
    const link = detailHref(c);
    const tier = tierLabel(c);
    return `
"""
if old_html4 not in html_text:
    raise SystemExit('html render anchor not found')
html_text = html_text.replace(old_html4, new_html4, 1)

old_html5 = """        <div class=\"report-block\"><span class=\"status-badge status-normal\">Live</span></div>
        <div class=\"report-block\">${money(c.lifetime_purchases)}<span class=\"muted\">Lifetime</span></div>
        <div class=\"report-block\">${money(c.ytd_purchases)}<span class=\"muted\">${new Date().getFullYear()} YTD</span></div>
"""
new_html5 = """        <div class=\"report-block\"><span class=\"status-badge status-normal\">Live</span></div>
        <div class=\"report-block\">${esc(tier.short)}<span class=\"muted\">${esc(tier.full)}</span></div>
        <div class=\"report-block\">${money(c.lifetime_purchases)}<span class=\"muted\">Lifetime</span></div>
        <div class=\"report-block\">${money(c.ytd_purchases)}<span class=\"muted\">${new Date().getFullYear()} YTD</span></div>
"""
if old_html5 not in html_text:
    raise SystemExit('html rows anchor not found')
html_text = html_text.replace(old_html5, new_html5, 1)

proxy.write_text(proxy_text)
html.write_text(html_text)
print(proxy_backup)
print(html_backup)
