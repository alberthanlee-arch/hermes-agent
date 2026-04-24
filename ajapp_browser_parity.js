const fs = require('fs');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright');

const helper = process.env.HOME + '/.hermes/scripts/lisa-secret';
const secret = 'production-dna-erp-admin';
const getField = (field) => execFileSync(helper, ['get', secret, '--field', field], { encoding: 'utf8' }).trim();
const username = getField('username');
const password = getField('password');
const outPath = process.argv[2];
if (!outPath) {
  console.error('usage: node ajapp_browser_parity.js OUT_PATH');
  process.exit(2);
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  const page = await context.newPage();
  const result = { observed_at_utc: new Date().toISOString(), canonical_login: 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html' };
  try {
    await page.goto(result.canonical_login, { waitUntil: 'networkidle', timeout: 60000 });
    result.login_page_title = await page.title();
    const loginResp = await page.evaluate(async ({ username, password }) => {
      const resp = await fetch('/auth/login?next=%2Fstatic%2Fsystem-health.html', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ username, password })
      });
      const text = await resp.text();
      let body;
      try { body = JSON.parse(text); } catch { body = { _text: text.slice(0, 2000) }; }
      return { status: resp.status, body };
    }, { username, password });
    result.login_response = {
      status: loginResp.status,
      has_token: !!(loginResp.body && loginResp.body.token),
      has_user: !!(loginResp.body && loginResp.body.user),
      body_preview: loginResp.body && typeof loginResp.body === 'object' ? {
        user: loginResp.body.user || null,
        ok: loginResp.body.ok,
        error: loginResp.body.error || null
      } : loginResp.body
    };
    await page.goto('https://ajapp.dnacouture.net/static/system-health.html', { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForTimeout(3000);
    result.page_title = await page.title();
    result.page_url = page.url();
    result.rendered_text = (await page.locator('body').innerText()).slice(0, 12000);
    const fetched = await page.evaluate(async () => {
      const paths = ['/api/ajapp/system-health/overview', '/api/ajapp/gsa-sync/overview', '/api/ajapp/activity'];
      return await Promise.all(paths.map(async (p) => {
        const r = await fetch(p, { credentials: 'include' });
        const text = await r.text();
        let body;
        try { body = JSON.parse(text); } catch { body = { _text: text.slice(0, 5000) }; }
        return { path: p, status: r.status, body };
      }));
    });
    result.fetches = fetched;
    result.console_errors = [];
  } catch (e) {
    result.error = String(e && e.stack || e);
  } finally {
    await browser.close();
  }
  fs.writeFileSync(outPath, JSON.stringify(result, null, 2));
  console.log(JSON.stringify({ outPath, status: result.error ? 'error' : 'ok', page_title: result.page_title, page_url: result.page_url }, null, 2));
})().catch(err => { console.error(err); process.exit(1); });
