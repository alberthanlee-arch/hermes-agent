from app import create_app
from bs4 import BeautifulSoup

app = create_app()
with app.app_context():
    from app.gsa.web_session import _get_web_session, _base_url
    session = _get_web_session()
    r = session.get(_base_url() + '/SalesOrder/Detail/44983', timeout=20)
    soup = BeautifulSoup(r.text, 'html.parser')
    for fg in soup.select('div.form-group'):
        label = fg.select_one('label')
        if not label:
            continue
        lab = label.get_text(' ', strip=True)
        if lab in ['Customer','Order Date','PO Number','Terms','Ship Date','Cancel Date','Sale Type']:
            print('===', lab)
            print(fg.get_text(' | ', strip=True)[:1000])
            for inp in fg.select('input, select, textarea, option[selected]'):
                print('  EL', inp.name, inp.get('name'), inp.get('value'), inp.get_text(' ', strip=True)[:200])
