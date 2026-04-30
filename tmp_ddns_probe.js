const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
function scrub(s){return String(s||'').replaceAll(secret.password,'[REDACTED]').replace(/("(?:passwd|password|key|private_key|token|username)"\s*:\s*")[^"]+/gi,'$1[REDACTED]').replace(/("sid"\s*:\s*")[^"]+/gi,'$1[REDACTED]')}
async function rpc(page,sid,module,method,params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{
 const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true, viewport:{width:1600,height:1200}});
 const seen=[];
 page.on('request', req=>{const pd=req.postData()||''; if(req.url().includes('/rpc') && /ddns|dynamicdns|domain|wan_ip|dns/i.test(pd)) seen.push(['REQ',scrub(pd).slice(0,2000)]);});
 page.on('response', async res=>{if(res.url().includes('/rpc')){let t=''; try{t=await res.text()}catch{}; if(/ddns|domain|wan_ip|pub_ip|dns|glddns|error/i.test(t)) seen.push(['RES',scrub(t).slice(0,2500)]);}});
 await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password);
 const loginP=page.waitForResponse(async r=>{if(!r.url().includes('/rpc')) return false; try{return !!(await r.json()).result?.sid}catch{return false}}, {timeout:15000});
 await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await loginP).json()).result.sid; await page.waitForTimeout(1500);
 const methods=['get_config','get_status','get_ddns_status','get_ddns_config','get_info','get_domain','get_wan_ip','enable','update','sync'];
 const mods=['ddns','dynamicdns'];
 const results={};
 for(const mod of mods){ for(const m of methods){ try{results[mod+'.'+m]=await rpc(page,sid,mod,m,{})}catch(e){results[mod+'.'+m]='ERR '+e.message.split('\n')[0]} }}
 try{ await page.getByText('APPLICATIONS',{exact:true}).click(); await page.waitForTimeout(600); await page.getByText('Dynamic DNS',{exact:true}).click(); await page.waitForTimeout(4000); results.body=(await page.locator('body').innerText()).slice(0,3000); }catch(e){results.ui='ERR '+e.message}
 console.log(scrub(JSON.stringify({results, seen},null,2)));
 await browser.close();
})();
