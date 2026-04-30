const fs = require('fs');
const { chromium } = require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true});
 const seen=[];
 page.on('request', req=>{
   const u=req.url(); if(u.includes('/rpc')||u.toLowerCase().includes('vpn')||u.toLowerCase().includes('wireguard')) seen.push(['REQ', req.method(), u, (req.postData()||'').replace(secret.password,'[REDACTED]').slice(0,500)]);
 });
 page.on('response', async res=>{
   const u=res.url(); if(u.includes('/rpc')||u.toLowerCase().includes('vpn')||u.toLowerCase().includes('wireguard')) { let t=''; try{t=await res.text()}catch{}; seen.push(['RES', res.status(), u, t.replace(secret.password,'[REDACTED]').slice(0,800)]); }
 });
 await page.goto('https://127.0.0.1:18443', {waitUntil:'networkidle', timeout:30000});
 console.log('title', await page.title());
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 await page.click('button:has-text("Login"), button[type="submit"]');
 await page.waitForTimeout(6000);
 console.log('url', page.url());
 console.log('text', (await page.locator('body').innerText()).slice(0,2000));
 console.log('seen');
 for (const x of seen) console.log(JSON.stringify(x));
 await browser.close();
})();
