const fs = require('fs'); const { chromium } = require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]')}
async function rpc(page, sid, module, method, params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{
 const target='USA_us-phx-wg-202';
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[];
 page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /vpn-client|wg-client|peer_id|start|set|enable|tunnel/i.test(pd)) seen.push(['REQ', scrub(pd).slice(0,1500)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/status_list|tunnels|peer_id|error|ok|success/i.test(t)) seen.push(['RES', scrub(t).slice(0,1500)]);}});
 await page.goto('https://127.0.0.1:18443', {waitUntil:'networkidle'});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginRespP=page.waitForResponse(async res=>{ if(!res.url().includes('/rpc')) return false; try{const j=await res.json(); return !!j.result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]');
 const sid=(await (await loginRespP).json()).result.sid;
 await page.waitForTimeout(2500);
 const before=await rpc(page,sid,'vpn-client','get_status',{});
 await page.getByText('VPN', {exact:true}).first().click(); await page.waitForTimeout(500);
 await page.getByText('WireGuard Client', {exact:true}).first().click(); await page.waitForTimeout(3500);
 const row=page.locator('tr').filter({hasText: target}).first();
 await row.scrollIntoViewIfNeeded(); await page.waitForTimeout(500);
 await row.locator('.operation').click({timeout:5000});
 await page.waitForTimeout(500);
 await page.locator('.gl-dropdown-item:has-text("Start")').filter({visible:true}).last().click({timeout:5000});
 console.log('clicked start', target);
 await page.waitForTimeout(12000);
 const after=await rpc(page,sid,'vpn-client','get_status',{});
 const tunnel=await rpc(page,sid,'vpn-client','get_tunnel',{});
 console.log('before', JSON.stringify(before));
 console.log('after', JSON.stringify(after));
 console.log('tunnel', JSON.stringify(tunnel));
 console.log('seen_tail'); for(const x of seen.slice(-40)) console.log(JSON.stringify(x));
 await browser.close();
})();
