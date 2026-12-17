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
 const select=async name=>{
  if(!(await page.locator('#categories').isVisible()))await page.locator('#categoryToggle').click();
  await page.locator('#categories button').filter({hasText:name}).click();
 };
 const service=async name=>{
  if(await page.locator('#backServices').isVisible())await page.locator('#backServices').click();
  assert.equal(await count(),0,'Service chooser must not show mixed results');
  await page.locator('#subcategories').getByRole('button',{name,exact:true}).click();
 };
 // Capture outbound directions without contacting an external maps provider.
 const destination=async(card)=>{
  await page.evaluate(()=>{
   window.__qaDirections={confirm:window.confirm,open:window.open,url:null};
   window.confirm=()=>true;
   window.open=(url)=>{window.__qaDirections.url=String(url);return null;};
  });
  await card.getByRole('button',{name:'Directions',exact:true}).click();
  const url=await page.evaluate(()=>{
   const captured=window.__qaDirections.url;
   window.confirm=window.__qaDirections.confirm;window.open=window.__qaDirections.open;
   delete window.__qaDirections;
   return captured;
  });
  assert.ok(url,'Expected a navigation target');
  return new URL(url).searchParams.get('destination');
 };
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
 await select('Public Services');assert.equal(await count(),0,'Public Services opens chooser only');assert.equal(await page.locator('#subcategories button').count(),7);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),'Mobile submenu must fit viewport');await service('Emergency & SOS');assert.equal(await count(),5);for(const n of ['112','199','1401','1441','1460'])assert.ok(await page.locator('#results article').filter({hasText:n}).count());
 await service('Citizen Service Centres (KEP)');assert.equal(await count(),9);
 assert.match(await page.locator('#results article').first().innerText(),/ΚΕΠ Λάρνακας/);
 await service('Police');
 assert.ok(await count()>5,'Public services must not have the Free Edition five-result cap');
 const policeBefore=await count();
 assert.equal(await page.getByRole('button',{name:'Show more',exact:true}).count(),0,'Free must not expose pagination controls');
 await page.locator('#settings').click();await page.locator('#premium').check();await page.locator('#close').click();
 assert.ok(await count()<policeBefore,'Premium preview uses paged results');
 await page.getByRole('button',{name:'Show more',exact:true}).click();
 assert.ok(await count()>20,'Premium pagination loads additional results');
 await page.locator('#settings').click();await page.locator('#premium').uncheck();await page.locator('#close').click();
 assert.equal(await count(),policeBefore,'Returning to Free preserves the complete public directory');
 assert.equal(await page.getByRole('button',{name:'Show more',exact:true}).count(),0);
 await page.locator('#placeSearch').fill('zz_no_such_service_zz');assert.equal(await count(),0);
 await service('Postal Services');
 assert.equal(await page.locator('#placeSearch').inputValue(),'');
 assert.ok(await count()>0,'Postal services must show real locations after changing filter');
 await service('Municipal Services');
 assert.equal(await count(),20);assert.match(await page.locator('#results article').first().innerText(),/Λάρνακας/);
 assert.equal(await page.locator('#results article').filter({hasText:'Distance unavailable'}).count(),2);
 assert.equal(await page.locator('#results').getByRole('button',{name:'Call',exact:true}).count(),19);
 assert.equal(await page.locator('#results').getByRole('button',{name:'Show more',exact:true}).count(),0);
 const nicosiaHall=page.locator('#results article').filter({hasText:'Δημαρχείο Λευκωσίας'});
 assert.equal(await nicosiaHall.count(),1);
 assert.match(await nicosiaHall.innerText(),/Επτανήσου 11/);
 assert.doesNotMatch(await nicosiaHall.innerText(),/Distance unavailable/);
 assert.equal(await nicosiaHall.getByRole('button',{name:'Directions',exact:true}).count(),1);
 assert.equal(await destination(nicosiaHall),'35.1735194,33.3656306','Mapped civic navigation matches native coordinate policy');
 const aglantzia=page.locator('#results article').filter({hasText:'Αγλαντζιά'});
 assert.equal(await aglantzia.count(),1);
 assert.doesNotMatch(await aglantzia.innerText(),/Distance unavailable/);
 assert.equal(await aglantzia.getByRole('button',{name:'Directions',exact:true}).count(),1);
 const engomi=page.locator('#results article').filter({hasText:'Έγκωμη'});
 assert.equal(await engomi.count(),1);
 assert.match(await engomi.innerText(),/Κυριάκου Μάτση 42/);
 assert.doesNotMatch(await engomi.innerText(),/Distance unavailable/);
 assert.equal(await engomi.getByRole('button',{name:'Directions',exact:true}).count(),1);
 const municipalCall=page.waitForEvent('dialog');
 const callClick=nicosiaHall.getByRole('button',{name:'Call',exact:true}).click();
 const callDialog=await municipalCall;assert.match(callDialog.message(),/no call placed.*22797000/);
 await callDialog.accept();await callClick;
 console.log('Municipal directory: 20 free offices, 19 call actions, 2 explicitly unlocated offices');
 await service('Fire & Rescue');
 await page.waitForFunction(()=>document.querySelectorAll('#results article').length===15);
 assert.equal(await count(),15,'All official fire stations must be visible');
 assert.equal(await page.locator('#results article').filter({hasText:'Distance unavailable'}).count(),0);
 await service('Courts & Legal Services');
 assert.equal(await count(),25);
 assert.equal(await page.getByRole('button',{name:'Show more',exact:true}).count(),0);
 await page.locator('#placeSearch').fill('Larnaca');assert.ok(await count()>0&&await count()<25);assert.match(await page.locator('#results article').first().innerText(),/Larnaca/i);await page.locator('#clearSearch').click();assert.equal(await count(),25);
 assert.equal(await page.locator('#results article').filter({hasText:'Distance unavailable'}).count(),13);
 assert.equal(await page.locator('#results').getByRole('button',{name:'Directions',exact:true}).count(),25);
 const paphosCourt=page.locator('#results article').filter({hasText:'Paphos District Court'});assert.match(await paphosCourt.innerText(),/Distance unavailable/);assert.equal(await paphosCourt.getByRole('button',{name:'Directions',exact:true}).count(),1);
 assert.match(await destination(paphosCourt),/Paphos District Court,.*Paphos/i,'Address-only court links use the real address, not null coordinates');
 await select('Hospitals & Clinics');const healthCount=await count();assert.equal(healthCount,8,'All eight official public hospitals must contain mapped locations');assert.equal(await page.locator('#results article').filter({hasText:'Distance unavailable'}).count(),0);assert.match(await page.locator('#results').innerText(),/Official public hospitals/);console.log('Official public hospitals mapped: '+healthCount+'/8');
 await select('Markets');await page.locator('#settings').click();await page.locator('#lat').fill('34.92001');await page.locator('#lon').fill('33.62001');await page.locator('#virtual').click();
 await page.locator('#settings').click();await page.locator('summary').click();let metrics=JSON.parse(await page.locator('#metrics').innerText());assert.ok(metrics.cacheHits>=1);console.log('Sandbox metrics',metrics);await page.locator('#close').click();
 // Category switching must work without connectivity after the country pack is loaded.
 await context.setOffline(true);
 await select('All');
 for(const key of ['food','pharmacy','atm','fuel','health','services','sos']){
  assert.equal(await page.locator('#results [data-group="'+key+'"]').count(),1,'All must contain '+key);
 }
 for(const key of ['food','pharmacy','atm','fuel']){
  const section=page.locator('#results [data-group="'+key+'"]');
  assert.ok(await section.locator('article').count()>0&&await section.locator('article').count()<=5);
  assert.equal(await section.getByRole('button',{name:/Show all/}).count(),0);
 }
 for(const key of ['police','post_office','townhall','fire_station','courthouse','citizen_service']){
  assert.equal(await page.locator('#results [data-group="'+key+'"]').count(),0,'All must not mix civic listings');
 }
 assert.equal(await page.locator('#results').getByRole('button',{name:/^Show (all|more|less)/}).count(),0);
 await page.getByRole('button',{name:'Browse public services',exact:true}).click();
 await service('Municipal Services');assert.equal(await count(),20,'Uncapped municipal directory remains accessible offline');
 await service('Citizen Service Centres (KEP)');assert.equal(await count(),9);
 assert.equal(await page.locator('#results').getByRole('button',{name:/^Show (all|more|less)/}).count(),0);
 console.log('Offline grouped All, two-level civic menu and Free caps verified');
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
 // A stale local pack must display results before a slow update completes.
 await page.evaluate(()=>localStorage.removeItem('taploc-pack-checked:../data/packs/cyprus.sqlite.gz'));
 let releaseUpdate;
 const holdUpdate=new Promise(resolve=>{releaseUpdate=resolve});
 let updateRequested=false;
 await page.route('**/data/packs/cyprus.sqlite.gz',async route=>{
  updateRequested=true;
  await holdUpdate;
  await route.fulfill({status:200,body:'invalid gzip payload',contentType:'application/octet-stream'});
 });
 await page.reload({waitUntil:'load'});
 await page.waitForFunction(()=>document.querySelector('#results article'),{},{timeout:30000});
 await select('Markets');assert.ok(await count()>0&&await count()<=5);
 assert.equal(updateRequested,true,'Stale pack should trigger a refresh');
 console.log('Cached POIs rendered while the update response was held');
 const rejected=page.waitForEvent('console',{predicate:m=>m.text().includes('Rejected POI pack refresh'),timeout:10000});
 releaseUpdate();
 await rejected;
 await page.unroute('**/data/packs/cyprus.sqlite.gz');
 await page.waitForFunction(()=>document.querySelector('#offlineStatus').textContent.startsWith('Offline ready'),{},{timeout:30000});
 console.log('Corrupt downloaded pack rejected; last working SQLite database retained');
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
 await select('Public Services');await service('Citizen Service Centres (KEP)');assert.equal(await count(),9);
 await service('Municipal Services');assert.equal(await count(),20);assert.equal(await page.locator('#results article').filter({hasText:'Distance unavailable'}).count(),2);
 await service('Fire & Rescue');assert.equal(await count(),15);
 await service('Courts & Legal Services');assert.equal(await count(),25);
 await select('Hospitals & Clinics');assert.equal(await count(),healthCount);console.log('Offline reload: markets, pharmacies, duty, KEP, fire stations, courts and official hospitals rendered without network');
 assert.deepEqual(errors,[]);
 const noPack=await browser.newContext({serviceWorkers:'block'});
 const emergency=await noPack.newPage();
 await emergency.route('**/data/packs/cyprus.sqlite.gz',route=>route.abort());
 await emergency.route('https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/**',async route=>{
  const file=new URL(route.request().url()).pathname.split('/').pop();
  if(!['sql-wasm.js','sql-wasm.wasm'].includes(file))return route.abort();
  await route.fulfill({body:readFileSync(require.resolve('sql.js/dist/'+file)),contentType:file.endsWith('.wasm')?'application/wasm':'application/javascript',headers:{'Access-Control-Allow-Origin':'*'}});
 });
 await emergency.goto('http://127.0.0.1:8765/test-lab/index.html');
 await emergency.waitForFunction(()=>document.querySelector('#status').textContent.includes('Unable to load Cyprus SQLite pack'));
 await emergency.locator('#categories button').filter({hasText:'Public Services'}).click();
 await emergency.getByRole('button',{name:'Emergency & SOS'}).click();
 assert.equal(await emergency.locator('#results article').count(),5);
 let called=false;emergency.on('dialog',async dialog=>{called=true;assert.match(dialog.message(),/no call placed/);await dialog.accept()});
 await emergency.getByRole('button',{name:'Test call'}).first().click();assert.ok(called);
 await noPack.close();
 console.log('Browser checks passed; offline restart, offline category switching, significant movement and SOS without SQLite verified');
}finally{await browser.close()}


