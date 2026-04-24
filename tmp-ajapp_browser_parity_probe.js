const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright');

const BASE = 'https://ajapp.dnacouture.net';
const LOGIN_URL = `${BASE}/auth/login?next=%2Fstatic%2Fsystem-health.html`;
const INCIDENT_DIR = path.join(process.env.HOME, '.hermes', 'incidents');
fs.mkdirSync(INCIDENT_DIR, { recursive: true });

function sh(args) {
  return execFileSync(path.join(process.env.HOME, '.hermes', 'scripts', 'lisa-secret'), args, { encoding: 'utf8' }).trim();
}

(async () => {
  const username = sh(['get', 'production-dna-erp-admin', '--field', 'username']);
  const password = sh(['get', 'production-dna-erp-admin', '--field', 'password']);
  const ts = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  const outPath = path.join(INCIDENT_DIR, `${ts}-ajapp-system-health-browser.json`);
  const latestPath = path.join(INCIDENT_DIR, 'current-ajapp-browser.json');
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const result = { ok: false, steps: [] };
  try {
    const resp = await page.goto(LOGIN_URL, { waitUntil: 'domcontentloaded', timeout: 45000 });
    result.steps.push({ step: 'goto_login', status: resp ? resp.status() : null, url: page.url() });
    await page.fill('input[name="username"], input[type="text"]', username);
    await page.fill('input[name="password"], input[type="password"]', password);
    await Promise.all([
      page.waitForLoadState('networkidle', { timeout: 45000 }).catch(() => {}),
      page.click('button[type="submit"], button:has-text("Login"), button:has-text("Sign in")')
    ]);
    result.steps.push({ step: 'submitted', url: page.url() });
    await page.waitForTimeout(3000);
    result.after_login_url = page.url();
    result.title = await page.title();
    const bodyText = await page.locator('body').innerText();
    result.body_snippet = bodyText.replace(/\s+/g, ' ').slice(0, 4000);
    result.fetches = await page.evaluate(async () => {
      const paths = ['/api/ajapp/system-health/overview', '/api/ajapp/gsa-sync/overview', '/api/ajapp/activity'];
      return Promise.all(paths.map(async (p) => {
        const r = await fetch(p, { credentials: 'include' });
        let body;
        try { body = await r.json(); } catch (e) { body = { parse_error: String(e) }; }
        return { path: p, status: r.status, body };
      }));
    });
    result.ok = true;
  } catch (e) {
    result.error = String(e && e.stack || e);
  } finally {
    fs.writeFileSync(outPath, JSON.stringify(result, null, 2));
    fs.writeFileSync(latestPath, JSON.stringify(result, null, 2));
    await browser.close();
  }
  console.log(JSON.stringify({ outPath, latestPath, ok: result.ok, title: result.title, after_login_url: result.after_login_url }, null, 2));
})();
