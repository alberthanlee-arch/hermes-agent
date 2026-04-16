from app import create_app
from bs4 import BeautifulSoup

app = create_app()
with app.app_context():
    from app.gsa.web_session import _get_web_session, _base_url
    session = _get_web_session()
    order_id = 44983
    r = session.get(_base_url() + f"/SalesOrder/Detail/{order_id}", timeout=20)
    text = r.text
    print('URL', r.url)
    print('STATUS', r.status_code)
    for pat in ['SO144983', 'ALAVASE', 'Status', 'Order Date', 'Total', 'Grand Total', 'SalesOrderId']:
        i = text.find(pat)
        print('PAT', pat, i)
        if i != -1:
            print(text[max(0, i-200):i+400])
            print('\n---\n')
    soup = BeautifulSoup(text, 'html.parser')
    texts = [t.strip() for t in soup.stripped_strings]
    targets = ['Status', 'Order Date', 'Customer', 'Customer Name', 'Total', 'Grand Total', 'Ship Date', 'SO#', 'Sales Order', 'Sales Order #SO144983']
    for i, t in enumerate(texts):
        if t in targets:
            print('TEXTIDX', i, t)
            print(texts[i:i+12])
            print('---')
