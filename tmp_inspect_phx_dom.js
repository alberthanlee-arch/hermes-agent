const fs=require('fs'); const {chromium}=require('playwright'); const secret=JSON.parse(fs.readFileSync('/Users/lee/.hermes/profiles/lisa/home/shared/lisa-secrets/router-192-168-8-1.json','utf8'));
(async()=>{const browser=await chromium.launch({headless:true}); const page=await browser.newPage({ignoreHTTPSErrors:true,viewport:{width:1600,height:1200}}); await page.goto('https://127.0.0.1:18443',{waitUntil:'networkidle'}); await page.fill('input[type="password"], input[placeholder*="password" i]', secret.password); await page.click('button:has-text("Login"), button[type="submit"]'); await page.waitForTimeout(3000); await page.getByText('VPN',{exact:true}).first().click(); await page.waitForTimeout(500); await page.getByText('WireGuard Client',{exact:true}).first().click(); await page.waitForTimeout(3000);
const data=await page.evaluate(()=>{
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_ELEMENT); const arr=[]; let n;
 while(n=walker.nextNode()){ if((n.innerText||'').includes('USA_us-phx-wg-202')){ arr.push({tag:n.tagName, cls:n.className, text:(n.innerText||'').slice(0,500), html:n.outerHTML.slice(0,1000), rect:(()=>{const r=n.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height}})()}); }}
 return arr.slice(-20);
});
console.log(JSON.stringify(data,null,2));
await browser.close();})();
