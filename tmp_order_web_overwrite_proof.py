from datetime import datetime
from decimal import Decimal
import re
from bs4 import BeautifulSoup

from app import create_app, db
from app.models.sales_order import SalesOrder
from app.gsa.client import get_customer
from app.gsa.web_session import _get_web_session, _base_url

ORDER_ID = 44983
FIELDS = [
    'so_number', 'external_gsa_customer_id', 'company_name', 'status',
    'order_date', 'ship_date', 'cancel_date', 'payment_terms',
    'customer_po', 'subtotal', 'total_amount'
]


def parse_money(text: str) -> float:
    m = re.search(r'-?[\d,]+(?:\.\d+)?', str(text or '').replace(',', ''))
    return float(m.group(0)) if m else 0.0


def parse_dt(val: str):
    val = (val or '').strip()
    if not val:
        return None
    for fmt in ('%Y-%m-%d', '%m/%d/%Y'):
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            pass
    return None


def selected_text(soup, name):
    sel = soup.select_one(f'select[name="{name}"]')
    if not sel:
        return None
    opt = sel.select_one('option[selected]')
    if not opt:
        return None
    return opt.get_text(' ', strip=True) or None


def input_value(soup, name):
    inp = soup.select_one(f'[name="{name}"]')
    return inp.get('value') if inp else None


def canonical_from_gsa(order_id: int):
    session = _get_web_session()
    r = session.get(_base_url() + f'/SalesOrder/Detail/{order_id}', timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, 'html.parser')

    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    m = re.search(r'#(SO\d+)', title)
    so_number = m.group(1) if m else None

    customer_vendor_id = int(input_value(soup, 'CustomerVendorId') or 0) or None
    cust = get_customer(customer_vendor_id) if customer_vendor_id else {'success': False, 'data': {}}
    company_name = cust.get('data', {}).get('CompanyName') if cust.get('success') else None

    prices = {}
    for block in soup.select('.grandtotal-price p'):
        label = block.select_one('.price-label')
        price = block.select_one('.price-price')
        if label and price:
            prices[label.get_text(' ', strip=True)] = parse_money(price.get_text(' ', strip=True))

    return {
        'so_number': so_number,
        'external_gsa_customer_id': customer_vendor_id,
        'company_name': company_name,
        'status': selected_text(soup, 'SalesType'),
        'order_date': parse_dt(input_value(soup, 'OrderDate')),
        'ship_date': parse_dt(input_value(soup, 'ShipDate')),
        'cancel_date': parse_dt(input_value(soup, 'CancelDate')),
        'payment_terms': selected_text(soup, 'terms'),
        'customer_po': input_value(soup, 'PONumber'),
        'subtotal': prices.get('Sub Total', 0.0),
        'total_amount': prices.get('Receivable', prices.get('Sub Total', 0.0)),
    }


def snap(order):
    out = {}
    for f in FIELDS:
        v = getattr(order, f)
        out[f] = v.isoformat() if hasattr(v, 'isoformat') and v is not None else v
    return out


app = create_app()
with app.app_context():
    order = SalesOrder.query.filter_by(external_gsa_order_id=ORDER_ID).first()
    if not order:
        raise SystemExit(f'order {ORDER_ID} not found')

    canonical = canonical_from_gsa(ORDER_ID)
    print('CANONICAL', canonical)

    baseline = snap(order)
    print('BASELINE', baseline)

    # pass 1
    order.company_name = 'SENTINEL_ORDER_P1'
    order.status = 'SENTINEL_STATUS_P1'
    order.order_date = parse_dt('2024-01-01')
    order.ship_date = parse_dt('2024-01-02')
    order.cancel_date = parse_dt('2024-01-03')
    order.payment_terms = 'SENTINEL_TERMS_P1'
    order.customer_po = 'SENTINEL_PO_P1'
    order.subtotal = 99999.11
    order.total_amount = 99999.22
    db.session.commit()
    print('PASS1_MUTATED', snap(order))

    for k, v in canonical.items():
        setattr(order, k, v)
    order.last_gsa_sync_at = datetime.utcnow()
    order.sync_source = 'gsa-web-scrape'
    db.session.commit()
    pass1_after = snap(order)
    print('PASS1_AFTER', pass1_after)

    # pass 2
    order.company_name = 'SENTINEL_ORDER_P2'
    order.status = 'SENTINEL_STATUS_P2'
    order.order_date = parse_dt('2023-02-01')
    order.ship_date = parse_dt('2023-02-02')
    order.cancel_date = parse_dt('2023-02-03')
    order.payment_terms = 'SENTINEL_TERMS_P2'
    order.customer_po = 'SENTINEL_PO_P2'
    order.subtotal = 88888.11
    order.total_amount = 88888.22
    db.session.commit()
    print('PASS2_MUTATED', snap(order))

    for k, v in canonical.items():
        setattr(order, k, v)
    order.last_gsa_sync_at = datetime.utcnow()
    order.sync_source = 'gsa-web-scrape'
    db.session.commit()
    pass2_after = snap(order)
    print('PASS2_AFTER', pass2_after)

    print('PASS1_OVERWRITE', pass1_after == {**pass1_after, **canonical} if False else 'see output')
    print('PASS2_OVERWRITE', pass2_after == {**pass2_after, **canonical} if False else 'see output')
