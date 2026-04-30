const fs = require('fs');
const { chromium } = require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){ if(!s) return ''; return s.replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').slice(0,2000); }
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1400,height:1000}});
 const seen=[];
 page.on('request', req=>{ const u=req.url(); const pd=req.postData()||''; if(u.includes('/rpc') && /vpn|wireguard|wg|mullvad|client|group|peer|server|ping|latency/i.test(pd)) seen.push(['REQ', scrub(pd)]); });
 page.on('response', async res=>{ const u=res.url(); if(u.includes('/rpc')) { let t=''; try{t=await res.text()}catch{}; if(/vpn|wireguard|wg|mullvad|client|group|peer|server|ping|latency|azire|ovpn/i.test(t)) seen.push(['RES', scrub(t)]); }});
 await page.goto('https://127.0.0.1:18443', {waitUntil:'networkidle'});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 await page.click('button:has-text("Login"), button[type="submit"]');
 await page.waitForTimeout(3000);
 console.log('after login body\n'+scrub((await page.locator('body').innerText()).slice(0,1200)));
 // click VPN menu and submenu candidates
 for (const text of ['VPN','WireGuard Client','VPN Dashboard']) {
   try { await page.getByText(text, {exact:false}).first().click({timeout:5000}); await page.waitForTimeout(3000); console.log('CLICKED', text); console.log(scrub((await page.locator('body').innerText()).slice(0,2000))); } catch(e) { console.log('CLICK_FAIL', text, e.message.split('\n')[0]); }
 }
 console.log('SEEN_COUNT', seen.length);
 for (const x of seen) console.log(JSON.stringify(x));
 await browser.close();
})();
