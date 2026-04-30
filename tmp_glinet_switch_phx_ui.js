const fs = require('fs');
const { chromium } = require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]')}
async function rpc(page, sid, module, method, params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{
 const target='USA_us-phx-wg-202';
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[];
 page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /vpn-client|wg-client|peer_id|set|start|enable/i.test(pd)) seen.push(['REQ', scrub(pd).slice(0,1000)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/vpn-client|wg-client|peer_id|status_list|tunnels|set|start|enable|error/i.test(t)) seen.push(['RES', scrub(t).slice(0,1000)]);}});
 await page.goto('https://127.0.0.1:18443', {waitUntil:'networkidle'});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginRespP=page.waitForResponse(async res=>{ if(!res.url().includes('/rpc')) return false; try{const j=await res.json(); return !!j.result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]');
 const sid=(await (await loginRespP).json()).result.sid;
 await page.waitForTimeout(2000);
 console.log('before', JSON.stringify(await rpc(page,sid,'vpn-client','get_status',{})));
 await page.getByText('VPN', {exact:true}).first().click(); await page.waitForTimeout(500);
 await page.getByText('WireGuard Client', {exact:true}).first().click(); await page.waitForTimeout(3000);
 await page.getByText(target, {exact:true}).first().scrollIntoViewIfNeeded();
 await page.getByText(target, {exact:true}).first().click();
 await page.waitForTimeout(1500);
 console.log('after row click body tail', scrub((await page.locator('body').innerText()).slice(-1200)));
 const apply=page.locator('button:has-text("Apply")').filter({hasNot: page.locator('.is-disabled')}).last();
 try { await page.locator('button:has-text("Apply")').last().click({timeout:5000}); console.log('clicked apply'); } catch(e) { console.log('apply click failed', e.message.split('\n')[0]); }
 await page.waitForTimeout(8000);
 const st=await rpc(page,sid,'vpn-client','get_status',{});
 const tun=await rpc(page,sid,'vpn-client','get_tunnel',{});
 console.log('after status', JSON.stringify(st));
 console.log('after tunnel', JSON.stringify(tun));
 console.log('seen'); for(const x of seen.slice(-60)) console.log(JSON.stringify(x));
 await browser.close();
})();
