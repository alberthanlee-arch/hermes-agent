from pathlib import Path
from datetime import datetime

stamp = datetime.now().strftime('%Y%m%d%H%M%S')
proxy = Path('/srv/dna-erp/app/routes/ajapp_proxy.py')
html = Path('/srv/dna-erp/app/static/customers.html')
proxy_text = proxy.read_text()
html_text = html.read_text()

proxy.with_name(f'{proxy.name}.bak-customer-list-cleanup-{stamp}').write_text(proxy_text)
html.with_name(f'{html.name}.bak-customer-list-cleanup-{stamp}').write_text(html_text)

old_import = """    from datetime import date
    from app.models.invoice import Invoice
    from app.models.customer import CustomerAccount
    from app import db as _db
"""
new_import = """    from datetime import date
    from app.models.invoice import Invoice
    from app.models.customer import CustomerAccount
    from app.models.sales_order import SalesOrder
    from app import db as _db
"""
if old_import not in proxy_text:
    raise SystemExit('proxy import anchor not found')
proxy_text = proxy_text.replace(old_import, new_import, 1)

old_block = """    lifetime_totals = {}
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

        lifetime_rows = (
"""
new_block = """    lifetime_totals = {}
    ytd_totals = {}
    tier_lookup = {}
    latest_order_lookup = {}
    latest_invoice_lookup = {}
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

        latest_order_rows = (
            _db.session.query(
                SalesOrder.external_gsa_customer_id,
                SalesOrder.so_number,
                SalesOrder.order_date,
                SalesOrder.workflow_status,
                SalesOrder.status,
            )
            .filter(SalesOrder.external_gsa_customer_id.in_(customer_ids))
            .order_by(SalesOrder.external_gsa_customer_id.asc(), SalesOrder.order_date.desc(), SalesOrder.updated_at.desc())
            .all()
        )
        for cid, so_number, order_date, workflow_status, status in latest_order_rows:
            if cid is None or int(cid) in latest_order_lookup:
                continue
            latest_order_lookup[int(cid)] = {
                'order_number': so_number or '',
                'order_date': order_date.isoformat() if order_date else None,
                'status': workflow_status or status or '',
            }

        latest_invoice_rows = (
            _db.session.query(
                Invoice.external_gsa_customer_id,
                Invoice.invoice_number,
                Invoice.invoice_date,
                Invoice.payment_status,
                Invoice.workflow_status,
            )
            .filter(Invoice.external_gsa_customer_id.in_(customer_ids))
            .order_by(Invoice.external_gsa_customer_id.asc(), Invoice.invoice_date.desc(), Invoice.updated_at.desc())
            .all()
        )
        for cid, invoice_number, invoice_date, payment_status, workflow_status in latest_invoice_rows:
            if cid is None or int(cid) in latest_invoice_lookup:
                continue
            latest_invoice_lookup[int(cid)] = {
                'invoice_number': invoice_number or '',
                'invoice_date': invoice_date.isoformat() if invoice_date else None,
                'status': payment_status or workflow_status or '',
            }

        lifetime_rows = (
"""
if old_block not in proxy_text:
    raise SystemExit('proxy block anchor not found')
proxy_text = proxy_text.replace(old_block, new_block, 1)

old_payload = """            \"city\": c[\"city\"], \"state\": c[\"state\"], \"url\": c.get(\"url\", \"\"),
            \"tier_level_id\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_id\") if str(c.get(\"id\", \"\")).isdigit() else None,
            \"tier_level_name\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_name\", \"\") if str(c.get(\"id\", \"\")).isdigit() else \"\",
            \"lifetime_purchases\": lifetime_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
            \"ytd_purchases\": ytd_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
        } for c in page_results],
"""
new_payload = """            \"city\": c[\"city\"], \"state\": c[\"state\"], \"url\": c.get(\"url\", \"\"),
            \"tier_level_id\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_id\") if str(c.get(\"id\", \"\")).isdigit() else None,
            \"tier_level_name\": tier_lookup.get(int(c[\"id\"]), {}).get(\"tier_level_name\", \"\") if str(c.get(\"id\", \"\")).isdigit() else \"\",
            \"lifetime_purchases\": lifetime_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
            \"ytd_purchases\": ytd_totals.get(int(c[\"id\"]), 0) if str(c.get(\"id\", \"\")).isdigit() else 0,
            \"last_order\": latest_order_lookup.get(int(c[\"id\"]), {}) if str(c.get(\"id\", \"\")).isdigit() else {},
            \"last_invoice\": latest_invoice_lookup.get(int(c[\"id\"]), {}) if str(c.get(\"id\", \"\")).isdigit() else {},
        } for c in page_results],
"""
if old_payload not in proxy_text:
    raise SystemExit('proxy payload anchor not found')
proxy_text = proxy_text.replace(old_payload, new_payload, 1)

old_css = """    .report-block{font-size:10.75px;color:#d7dee7;line-height:1.18;font-weight:500;}
    .report-block .muted{display:block;color:#8e9bad;font-size:9.75px;font-weight:400;}
"""
new_css = """    .report-block{font-size:10.75px;color:#d7dee7;line-height:1.18;font-weight:500;}
    .report-block .muted{display:block;color:#8e9bad;font-size:9.75px;font-weight:400;}
    .report-center{text-align:center;justify-self:center;align-self:center;min-width:72px;}
    .report-last{font-size:10.5px;line-height:1.18;}
    .report-last .muted{white-space:nowrap;}
"""
if old_css not in html_text:
    raise SystemExit('html css anchor not found')
html_text = html_text.replace(old_css, new_css, 1)

old_headers = """              <div>Customer Tier</div>
              <div>Lifetime Purchases</div>
              <div>YTD Purchases</div>
"""
new_headers = """              <div>Tier</div>
              <div>Lifetime</div>
              <div>YTD</div>
"""
if old_headers not in html_text:
    raise SystemExit('html header anchor not found')
html_text = html_text.replace(old_headers, new_headers, 1)

old_funcs = """function tierLabel(customer){
  const raw = String(customer.tier_level_name || '').trim();
  if(!raw) return {short:'—', full:'No tier'};
  const short = (raw.match(/\bT\\d+\b/i)?.[0] || raw.replace(/\s*-.*$/, '').trim() || raw).toUpperCase();
  return {short, full:raw};
}
function render(){
"""
new_funcs = """function tierLabel(customer){
  const raw = String(customer.tier_level_name || '').trim();
  if(!raw) return '—';
  return (raw.match(/\bT\d+\b/i)?.[0] || raw.replace(/\s*-.*$/, '').trim() || raw).toUpperCase();
}
function fmtShortDate(value){
  if(!value) return '—';
  const d = new Date(value);
  if(Number.isNaN(d.getTime())) return '—';
  return `${d.getMonth()+1}/${d.getDate()}/${String(d.getFullYear()).slice(-2)}`;
}
function lastActivityLabel(customer){
  const order = customer.last_order || {};
  const invoice = customer.last_invoice || {};
  const orderNum = String(order.order_number || '').trim();
  const invoiceNum = String(invoice.invoice_number || '').trim();
  const bits = [];
  if(orderNum){
    bits.push(`<div>${esc(orderNum)}</div><span class=\"muted\">SO ${esc(fmtShortDate(order.order_date))}</span>`);
  }
  if(invoiceNum){
    bits.push(`<div>${esc(invoiceNum)}</div><span class=\"muted\">INV ${esc(fmtShortDate(invoice.invoice_date))}</span>`);
  }
  return bits.length ? bits.join('') : '—';
}
function render(){
"""
if old_funcs not in html_text:
    raise SystemExit('html function anchor not found')
html_text = html_text.replace(old_funcs, new_funcs, 1)

old_render = """    const address = deriveAddressLine(customerName, rawAddress);
    const link = detailHref(c);
    const tier = tierLabel(c);
    return `
      <div class=\"report-row\">
        <div>
          <div class=\"customer-code\">${esc(code)}</div>
          <div class=\"report-title\"><a href=\"${link}\">${esc(displayName)}</a></div>
          <div class=\"report-desc customer-addr\">${esc(address)}</div>
        </div>
        <div class=\"report-block\">${esc(contact)}${phone && phone !== '—' ? `<span class=\"muted\">${esc(phone)}</span>` : ''}</div>
        <div class=\"report-block\"><span class=\"status-badge status-normal\">Live</span></div>
        <div class=\"report-block\">${esc(tier.short)}<span class=\"muted\">${esc(tier.full)}</span></div>
        <div class=\"report-block\">${money(c.lifetime_purchases)}<span class=\"muted\">Lifetime</span></div>
        <div class=\"report-block\">${money(c.ytd_purchases)}<span class=\"muted\">${new Date().getFullYear()} YTD</span></div>
        <div class=\"report-block\">—</div>
        <div class=\"report-block\">${esc(c.city || '—')}<span class=\"muted\">${esc(c.state || '—')}</span></div>
        <div class=\"report-block\"><a class=\"action-link\" href=\"${link}\" title=\"Open detail\"><i class=\"fa fa-ellipsis-h\"></i></a></div>
      </div>`;
"""
new_render = """    const address = deriveAddressLine(customerName, rawAddress);
    const link = detailHref(c);
    const tier = tierLabel(c);
    const lastActivity = lastActivityLabel(c);
    return `
      <div class=\"report-row\">
        <div>
          <div class=\"customer-code\">${esc(code)}</div>
          <div class=\"report-title\"><a href=\"${link}\">${esc(displayName)}</a></div>
          <div class=\"report-desc customer-addr\">${esc(address)}</div>
        </div>
        <div class=\"report-block\">${esc(contact)}${phone && phone !== '—' ? `<span class=\"muted\">${esc(phone)}</span>` : ''}</div>
        <div class=\"report-block report-center\"><span class=\"status-badge status-normal\">Live</span></div>
        <div class=\"report-block report-center\">${esc(tier)}</div>
        <div class=\"report-block report-center\">${money(c.lifetime_purchases)}</div>
        <div class=\"report-block report-center\">${money(c.ytd_purchases)}</div>
        <div class=\"report-block report-center\">—</div>
        <div class=\"report-block report-last\">${lastActivity}</div>
        <div class=\"report-block\"><a class=\"action-link\" href=\"${link}\" title=\"Open detail\"><i class=\"fa fa-ellipsis-h\"></i></a></div>
      </div>`;
"""
if old_render not in html_text:
    raise SystemExit('html render anchor not found')
html_text = html_text.replace(old_render, new_render, 1)

proxy.write_text(proxy_text)
html.write_text(html_text)
print(f'patched {proxy}')
print(f'patched {html}')
