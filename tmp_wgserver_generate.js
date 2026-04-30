const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key|preshared_key|public_key)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/("sid"\s*:\s*")[^"]+/gi,'$1[REDACTED]')}
async function rpc(page,sid,module,method,params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{
 const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[]; page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /wg-server|server|peer|config|start|enable|firewall/i.test(pd)) seen.push(['REQ',scrub(pd).slice(0,2000)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/wg-server|server|peer|config|status|error|result/i.test(t)) seen.push(['RES',scrub(t).slice(0,3000)]);}});
 await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'});
 await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginP=page.waitForResponse(async r=>{if(!r.url().includes('/rpc')) return false; try{return !!(await r.json()).result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await loginP).json()).result.sid; await page.waitForTimeout(2000);
 let before; try{ before=await rpc(page,sid,'wg-server','get_config',{});}catch(e){before='ERR '+e.message}
 console.log('before_get_config', scrub(JSON.stringify(before)));
 await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(500); await page.getByText('WireGuard Server',{exact:true}).first().click(); await page.waitForTimeout(3000);
 await page.getByText('Generate Configuration',{exact:true}).click(); await page.waitForTimeout(2000);
 console.log('after click body\n'+scrub((await page.locator('body').innerText()).slice(0,4000)));
 console.log('controls '+JSON.stringify(await page.locator('button,input,textarea').evaluateAll(els=>els.map((e,i)=>({i,tag:e.tagName,text:e.innerText||e.value||e.getAttribute('placeholder')||'',type:e.getAttribute('type'),disabled:e.disabled,cls:e.className}))),null,2));
 console.log('seen'); for(const x of seen) console.log(JSON.stringify(x));
 await browser.close();
})();
