from app import create_app
from bs4 import BeautifulSoup

app = create_app()
with app.app_context():
    from app.gsa.web_session import _get_web_session, _base_url
    session = _get_web_session()
    r = session.get(_base_url() + '/SalesOrder/Detail/44983', timeout=20)
    soup = BeautifulSoup(r.text, 'html.parser')
    for block in soup.select('.grandtotal-price p'):
        label = block.select_one('.price-label')
        price = block.select_one('.price-price')
        print((label.get_text(' ', strip=True) if label else ''), '=>', (price.get_text(' ', strip=True) if price else block.get_text(' ', strip=True)))
