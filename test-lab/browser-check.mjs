import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const require=createRequire(import.meta.url);
const browser=await chromium.launch({headless:true});
try {
 const context=await browser.newContext({viewport:{width:393,height:852},geolocation:{latitude:34.92,longitude:33.62},permissions:['geolocation']});
 const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.route('https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/**',async route=>{
  const file=new URL(route.request().url()).pathname.split('/').pop();
  if(!['sql-wasm.js','sql-wasm.wasm'].includes(file))return route.abort();
  await route.fulfill({body:readFileSync(require.resolve('sql.js/dist/'+file)),contentType:file.endsWith('.wasm')?'application/wasm':'application/javascript',headers:{'Access-Control-Allow-Origin':'*'}});
 });
 await page.goto('http://127.0.0.1:8765/test-lab/index.html');
 await page.waitForFunction(()=>document.querySelector('#results article'),{},{timeout:30000});
 const count=()=>page.locator('#results article').count();
 const select=async name=>page.locator('#categories button').filter({hasText:name}).click();
 await select('Markets');assert.ok(await count()>0&&await count()<=5);
 await select('Pharmacies');assert.ok(await count()>0&&await count()<=5);
 await page.locator('#settings').click();await page.locator('#premium').check();await page.locator('#close').click();assert.ok(await count()>5);
 await page.locator('#settings').click();await page.locator('#premium').uncheck();await page.locator('#close').click();
 await page.locator('#duty').click();
 // Pick the first day present in the shipped roster, not the runner's date.
 const meta=JSON.parse(readFileSync('data/duty/cyprus-duty.json','utf8'));
 await page.locator('#settings').click();await page.locator('#date').fill(meta.min_date);await page.locator('#applyDate').click();await page.locator('#close').click();
 await page.waitForFunction(()=>/on-duty pharmacies/.test(document.querySelector('#status').textContent)&&document.querySelector('#results article'));
 assert.ok(await count()>0);console.log('Duty cards on '+meta.min_date+': '+await count());
 await select('Public Services');await page.getByRole('button',{name:'Emergency & SOS'}).click();assert.equal(await count(),2);
 await select('Hospitals & Clinics');assert.match(await page.locator('#status').innerText(),/GeSY registry not connected/);
 await select('Markets');await page.locator('#settings').click();await page.locator('#lat').fill('34.92001');await page.locator('#lon').fill('33.62001');await page.locator('#virtual').click();
 await page.locator('#settings').click();await page.locator('summary').click();let metrics=JSON.parse(await page.locator('#metrics').innerText());assert.ok(metrics.cacheHits>=1);console.log('Sandbox metrics',metrics);await page.locator('#close').click();
 // Category switching must work without connectivity after the country pack is loaded.
 await context.setOffline(true);
 await select('All');assert.ok(await count()>0&&await count()<=20);
 await select('Markets');assert.ok(await count()>0&&await count()<=5);
 await select('Pharmacies');assert.ok(await count()>0&&await count()<=5);
 await page.locator('#duty').click();assert.ok(await count()>0);
 await context.setOffline(false);
 await select('Markets');
 await page.locator('#settings').click();await page.locator('#lat').fill('35.17');await page.locator('#lon').fill('33.36');await page.locator('#virtual').click();
 await page.locator('#settings').click();
 if(!(await page.locator('details').getAttribute('open')!==null))await page.locator('summary').click();
 const moved=JSON.parse(await page.locator('#metrics').innerText());assert.ok(moved.sqliteQueries>metrics.sqliteQueries);
 await page.locator('#close').click();
 await page.waitForFunction(()=>document.querySelector('#offlineStatus').textContent.startsWith('Offline ready'),{},{timeout:30000});
 await page.unroute('https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/**');
 await context.setOffline(true);
 await page.reload({waitUntil:'load'});
 await page.waitForFunction(()=>document.querySelector('#results article'),{},{timeout:30000});
 await select('Markets');assert.ok(await count()>0&&await count()<=5);
 await select('Pharmacies');assert.ok(await count()>0&&await count()<=5);
 await page.locator('#settings').click();await page.locator('#date').fill(meta.min_date);await page.locator('#applyDate').click();await page.locator('#close').click();
 await page.locator('#duty').click();
 await page.waitForFunction(()=>/on-duty pharmacies/.test(document.querySelector('#status').textContent)&&document.querySelector('#results article'));
 assert.ok(await count()>0);
 console.log('Offline reload: markets, pharmacies and saved duty roster rendered without network');
 assert.deepEqual(errors,[]);console.log('Browser checks passed; offline restart, offline category switching and significant movement verified');
}finally{await browser.close()}
