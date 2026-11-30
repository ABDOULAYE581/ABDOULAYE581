// Local HTTPS regression: login in a cross-site iframe with third-party cookies restricted.
process.env.AWS_EXECUTION_ENV='AWS_Lambda_nodejs22.x';
const dependency = require('node:module').createRequire(require('node:path').resolve(__dirname, '../../.cache/pro-review/package.json'));
const {chromium:pw}=dependency('playwright-core');const chromium=dependency('@sparticuz/chromium').default;
const assert=require('node:assert/strict');
(async()=>{
 const args=chromium.args.filter(arg=>arg!=='--disable-web-security');
 args.push('--host-resolver-rules=MAP review.arena.ai 127.0.0.1:8443, MAP app.arena.site 127.0.0.1:8443','--no-proxy-server','--ignore-certificate-errors');
 const browser=await pw.launch({executablePath:await chromium.executablePath(),args,headless:true});
 try{
  const page=await browser.newPage({ignoreHTTPSErrors:true});
  const cdp=await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCookieControls',{enableThirdPartyCookieRestriction:true,disableThirdPartyCookieMetadata:true,disableThirdPartyCookieHeuristics:true});
  await page.goto('https://review.arena.ai/');const frame=page.frameLocator('iframe');
  await frame.locator('#account-email').fill('superadmin@example.test');await frame.locator('#account-password').fill('demo');
  await frame.locator('main input[name="csrf"]').evaluate(input=>input.value='invalid-test');
  await frame.locator('.auth-submit').click();await frame.getByRole('link',{name:'Rouvrir le formulaire'}).waitFor();
  await frame.getByRole('link',{name:'Rouvrir le formulaire'}).click();
  for(const email of ['superadmin@example.test','admin@example.test']){
   if(email.startsWith('admin@'))await page.frames()[1].goto('https://app.arena.site/connexion');
   await frame.locator('#account-email').fill(email);await frame.locator('#account-password').fill('demo');await frame.locator('.auth-submit').click();
   await frame.locator('#mfa-code').waitFor({timeout:15000});
   const cookies=await page.context().cookies('https://app.arena.site');const cookie=cookies.find(c=>c.name==='__Host-call_demo_preview_session');
   assert.ok(cookie);assert.equal(cookie.secure,true);assert.equal(cookie.sameSite,'None');assert.ok(cookie.partitionKey);
  }
  console.log('HTTPS + iframe intersite + cookies tiers restreints : connexion acceptée, session partitionnée et étape 2FA atteinte.');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});
