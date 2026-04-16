from app import create_app
from bs4 import BeautifulSoup

app = create_app()
with app.app_context():
    from app.gsa.web_session import _get_web_session, _base_url
    session = _get_web_session()
    r = session.get(_base_url() + '/SalesOrder/Detail/44983', timeout=20)
    soup = BeautifulSoup(r.text, 'html.parser')
    names = ['SalesOrderId','OrderDate','CancelDate','ShipDate','PONumber','CustomerVendorId','CustomerId','TermsId','Status','StatusId','SaleTypeId','Memo','CustomerName','CompanyName']
    for name in names:
        els = soup.select(f'[name="{name}"]')
        print('===', name, len(els))
        for el in els[:5]:
            print(el.name, el.get('value'), el.get_text(' ', strip=True)[:200])
