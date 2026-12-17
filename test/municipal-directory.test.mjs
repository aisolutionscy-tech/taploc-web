import test from 'node:test';
import assert from 'node:assert/strict';
import {municipalCentres} from '../test-lab/municipal-centres.mjs';
import {defensibleDistance} from '../test-lab/engine.mjs';

test('municipal directory preserves the original 15 mapped offices and promotes reviewed Nicosia locations without changing identities',()=>{
 const mapped=municipalCentres.filter(p=>p.location_quality==='mapped');
 const rawCoordinates=[
 ['node/11880576221',34.91303,33.63754],['way/738548800',34.94878,33.58676],
 ['way/634987082',35.06384,33.5388],['node/7369493811',34.87011,33.59159],
 ['way/90868553',34.6748,33.04404],['way/8075619',34.77422,32.42298],
 ['way/28311217',35.14423,33.34342],['way/533934080',35.03598,32.42221],
 ['way/291150708',35.11011,33.30011],['way/256708494',35.1071,33.37848],
 ['node/12361418524',34.69115,32.95538],['node/1759842323',35.06471,33.96124],
 ['way/22790578',34.75933,32.45347],['way/35918784',34.70901,33.05005],
 ['way/1031012389',35.03828,33.84053]
 ];
 assert.equal(mapped.length,18);
 const cityHall=mapped.find(p=>p.id==='municipal/nicosia-townhall');
 assert.deepEqual([cityHall.lat,cityHall.lon],[35.1735194,33.3656306]);
 assert.equal(cityHall.map_source_id,'wikidata/Q124408034');
 assert.equal(cityHall.source,'https://www.wikidata.org/wiki/Q124408034');
 assert.equal(cityHall.contact_source,'https://www.nicosia.org.cy/el-GR/informations/contact/');
 assert.ok(Number.isFinite(defensibleDistance(cityHall,{lat:35.17,lon:33.36})));
 const aglantzia=mapped.find(p=>p.id==='municipal/nicosia-service-aglantzia');
 assert.deepEqual([aglantzia.lat,aglantzia.lon],[35.15601,33.39254]);
 assert.equal(aglantzia.map_source_id,'node/10102618921');
 assert.equal(aglantzia.source,'https://www.openstreetmap.org/node/10102618921');
 assert.equal(aglantzia.contact_source,'https://www.nicosia.org.cy/el-GR/informations/contact/');
 assert.equal(aglantzia.phone,'22797000');
 assert.ok(Number.isFinite(defensibleDistance(aglantzia,{lat:35.17,lon:33.36})));
 const engomi=mapped.find(p=>p.id==='municipal/nicosia-service-engomi');
 assert.deepEqual([engomi.lat,engomi.lon],[35.1685,33.3264]);
 assert.equal(engomi.map_source_id,'directory/engomi-municipality');
 assert.equal(engomi.source,'https://www.google.com/maps/dir/?api=1&destination=35.1685,33.3264');
 assert.match(engomi.map_evidence,/ngos1\.com\/CY\/Agios-Dometios\/144806199188079/);
 assert.equal(engomi.contact_source,'https://www.nicosia.org.cy/el-GR/informations/contact/');
 assert.equal(engomi.phone,'22797000');
 assert.ok(Number.isFinite(defensibleDistance(engomi,{lat:35.17,lon:33.36})));
 assert.deepEqual(mapped.filter(p=>p!==aglantzia&&p!==cityHall&&p!==engomi).map(p=>[p.id,p.lat,p.lon]),rawCoordinates.map(([id,lat,lon])=>['municipal/'+id,lat,lon]));
 assert.equal(municipalCentres.length,20);
 assert.equal(new Set(municipalCentres.map(p=>p.id)).size,20);
 assert.ok(municipalCentres.every(p=>p.name.trim()&&p.address.trim()&&p.category==='townhall'));
});

test('reviewed public office phones use the confirmed local or central contact, not a guessed district number',()=>{
 const byId=new Map(municipalCentres.map(p=>[p.id,p]));
 const reviewed={
 'node/11880576221':'24653333','way/90868553':'25884300','way/8075619':'26822270',
 'way/28311217':'22470470','way/533934080':'26321321','way/256708494':'22878688',
 'node/12361418524':'25395600','node/1759842323':'23811000','way/35918784':'25864100'
 };
 for(const [id,phone] of Object.entries(reviewed)){
  const p=byId.get('municipal/'+id);
  assert.equal(p.phone,phone);
  assert.match(p.website||p.contact_source,/^https:\/\//);
 }
 assert.equal(municipalCentres.filter(p=>/^\d{8}$/.test(p.phone)).length,19);
 assert.equal(byId.get('municipal/way/1031012389').phone,'');
});

test('Nicosia official address-only records remain callable and have no distance, never city centroids',()=>{
 const unlocated=municipalCentres.filter(p=>p.location_quality==='unlocated');
 assert.equal(unlocated.length,2);
 assert.equal(new Set(unlocated.map(p=>p.address)).size,2);
 for(const p of unlocated){
  assert.equal(p.lat,null);assert.equal(p.lon,null);
  assert.equal(p.phone,'22797000');
  assert.equal(p.source,'https://www.nicosia.org.cy/el-GR/informations/contact/');
  assert.equal(defensibleDistance(p,{lat:35.17,lon:33.36}),null);
 }
});
