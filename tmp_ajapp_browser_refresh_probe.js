const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
function getSecret(name){return JSON.parse(execFileSync(process.env.HOME+'/.hermes/scripts/lisa-secret',['get',name],{encoding:'utf8'}));}
(async()=>{
  const loginUrl='https://ajapp.dnacouture.net/auth/login?next=%2Fstatic%2Fsystem-health.html';
  const systemHealthUrl='https://ajapp.dnacouture.net/static/system-health.html';
  const secret=getSecret('production-dna-erp-admin');
  const browser=await chromium.launch({headless:true});
  const page=await browser.newPage();
  const out={observed_at:new Date().toISOString()};
  try{
    await page.goto(loginUrl,{waitUntil:'domcontentloaded',timeout:30000});
    await page.fill('input[name="username"], input[type="email"], input[autocomplete="username"]', String(secret.username||''));
    await page.fill('input[name="password"], input[type="password"]', String(secret.password||''));
    await Promise.all([
      page.waitForLoadState('networkidle',{timeout:30000}).catch(()=>{}),
      page.click('button[type="submit"], button:has-text("Sign in"), button:has-text("Sign In"), button:has-text("Login"), input[type="submit"]')
    ]);
    await page.goto(systemHealthUrl,{waitUntil:'domcontentloaded',timeout:30000});
    await page.waitForTimeout(4000);
    async function capture(label){
      const body=(await page.locator('body').innerText()).split(/\n+/).map(s=>s.trim()).filter(Boolean);
      const fetches=await page.evaluate(async()=>{
        const routes=['/api/ajapp/system-health/overview','/api/ajapp/gsa-sync/overview','/api/ajapp/activity','/auth/me'];
        const out={};
        for(const path of routes){
          const r=await fetch(path,{credentials:'include'});
          let body; try{body=await r.json();}catch(e){body={_parse_error:String(e)}}
          out[path]={status:r.status, body};
        }
        return out;
      });
      return {label, title:await page.title(), url:page.url(), body_preview:body.slice(55,140), fetches};
    }
    out.first=await capture('first');
    const refreshButton=page.locator('button', { hasText: 'Refresh all' }).first();
    out.refresh_button_count=await page.locator('button', { hasText: 'Refresh all' }).count();
    if(await refreshButton.count()){
      await refreshButton.click({timeout:5000}).catch(()=>{});
      out.clicked_refresh=true;
      await page.waitForTimeout(5000);
      out.second=await capture('second');
    } else {
      out.clicked_refresh=false;
    }
  }catch(e){out.error=String(e&&e.stack||e)}
  await browser.close();
  console.log(JSON.stringify(out,null,2));
})();
