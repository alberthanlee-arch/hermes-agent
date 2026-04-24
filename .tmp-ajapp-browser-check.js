
const { chromium } = require('playwright');
const fs = require('fs');
(async() => {
  const out = process.argv[2];
  const user = process.env.AJ_USER;
  const pass = process.env.AJ_PASS;
  const browser = await chromium.launch({headless:true});
  const page = await browser.newPage();
  const result = {ok:false, steps:[]};
  try {
    const url = 'https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html';
    const resp = await page.goto(url, {waitUntil:'domcontentloaded', timeout:30000});
    result.steps.push({step:'goto_login', status: resp && resp.status(), url: page.url()});
    await page.waitForSelector('input[name="username"], input[type="text"]', {timeout:10000});
    await page.locator('input[name="username"], input[type="text"]').first().fill(user);
    await page.locator('input[name="password"]').first().fill(pass);
    await page.locator('button[type="submit"], button:has-text("Login"), button:has-text("Sign in")').first().click();
    await page.waitForLoadState('networkidle', {timeout:30000}).catch(()=>null);
    await page.waitForTimeout(4000);
    result.steps.push({step:'submitted', url: page.url()});
    result.after_login_url = page.url();
    result.title = await page.title();
    const bodyText = await page.locator('body').innerText().catch(()=>null);
    result.body_snippet = bodyText ? bodyText.replace(/\s+/g,' ').slice(0,2500) : null;
    result.fetches = await page.evaluate(async () => {
      const endpoints=['/api/ajapp/system-health/overview','/api/ajapp/gsa-sync/overview','/api/ajapp/activity'];
      const rows=[];
      for (const p of endpoints) {
        const r = await fetch(p,{credentials:'include'});
        let body;
        try { body = await r.json(); } catch (e) { body = {parse_error:String(e)}; }
        rows.push({path:p,status:r.status,body});
      }
      return rows;
    });
    result.ok = true;
  } catch (e) {
    result.error = String(e && e.stack || e);
    result.title = await page.title().catch(()=>null);
    result.url = page.url();
    result.body_snippet = await page.locator('body').innerText().then(t=>t.replace(/\s+/g,' ').slice(0,1500)).catch(()=>null);
  } finally {
    await browser.close();
  }
  fs.writeFileSync(out, JSON.stringify(result, null, 2));
})();
