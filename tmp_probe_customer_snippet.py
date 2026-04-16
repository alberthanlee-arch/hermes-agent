from app import create_app

app = create_app()
with app.app_context():
    from app.gsa.web_session import _get_web_session, _base_url
    session = _get_web_session()
    r = session.get(_base_url() + '/SalesOrder/Detail/44983', timeout=20)
    text = r.text
    for pat in ['CustomerVendorId', 'customervendorid', 'Customer', 'ALAVASE', '19526']:
        i = text.find(pat)
        print('===', pat, i)
        if i != -1:
            print(text[max(0, i-600):i+2000])
            print('\n---\n')
