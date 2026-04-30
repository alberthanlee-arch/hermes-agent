const fs=require('fs'); const {chromium}=require('playwright');
const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
async function rpc(page,sid,module,method,params={}){return await page.evaluate(async ({sid,module,method,params})=>{const r=await fetch('/rpc',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:Date.now()%1e9,method:'call',params:[sid,module,method,params]})}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;},{sid,module,method,params});}
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true}); await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); const loginP=page.waitForResponse(async r=>{if(!r.url().includes('/rpc')) return false; try{return !!(await r.json()).result?.sid}catch{return false}}, {timeout:15000}); await page.click('button:has-text("Login"), button[type="submit"]'); const sid=(await (await loginP).json()).result.sid; await page.waitForTimeout(1000);
const before=await rpc(page,sid,'ddns','get_config',{});
let setRes, syncRes;
for (const params of [{enable_ddns:true},{enabled:true},{enable:true}, {...before, enable_ddns:true}]) {
 try { setRes=await rpc(page,sid,'ddns','set_config',params); setRes={params,result:setRes}; break; } catch(e) { setRes={params,error:e.message.split('\n')[0]}; }
}
try{syncRes=await rpc(page,sid,'ddns','sync',{})}catch(e){syncRes={error:e.message.split('\n')[0]}}
await new Promise(r=>setTimeout(r,5000));
const after=await rpc(page,sid,'ddns','get_config',{});
const status=await rpc(page,sid,'ddns','get_status',{});
console.log(JSON.stringify({before,setRes,syncRes,after,status},null,2)); await browser.close();})();
