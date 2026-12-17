import test from 'node:test';
import assert from 'node:assert/strict';
import {cyprusPhone,deduplicateNearby,defensibleDistance,directoryEligible,isDisplayable} from '../test-lab/engine.mjs';
const a={id:'node/1',name:'MAS',category:'supermarket',lat:34.92,lon:33.62,phone:'+357 24 123456',address:'Main street 10',location_quality:'mapped'};
test('Cyprus phone formats reconcile',()=>{
 assert.equal(cyprusPhone('00357 24 123456'),'24123456');
 assert.equal(cyprusPhone('+357 24 123456'),'24123456');
 assert.equal(cyprusPhone('24 123456'),'24123456');
 assert.equal(cyprusPhone('123'),'');
});
test('same business node and building with matching local identity merge',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'way/2',category:'grocery',lat:34.92005,phone:'24123456'}]).length,1);
});
test('distinct branches with same brand and phone are retained',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'node/2',lat:34.93}]).length,2);
});
test('conflicting addresses and phones prevent merging',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'node/2',address:'Main street 12'}]).length,2);
 assert.equal(deduplicateNearby([a,{...a,id:'node/3',phone:'24123457'}]).length,2);
});
test('different official pharmacy registrations are preserved',()=>{
 const p={...a,id:'cypharm/1',name:'Pharmacy',category:'pharmacy'};
 assert.equal(deduplicateNearby([p,{...p,id:'cypharm/2'}]).length,2);
});
test('approximate and unlocated records are not treated as exact duplicates',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'node/2',location_quality:'approximate'}]).length,2);
});
test('records without usable names do not appear',()=>{
 assert.equal(deduplicateNearby([{...a,name:' '}]).length,0);
});
test('distinct categories do not merge',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'node/2',category:'atm'}]).length,2);
});

test('mapped duplicate never removes official registration identity',()=>{
 const p={...a,id:'cypharm/1',name:'Pharmacy',category:'pharmacy',location_quality:'address_point'};
 const mapped={...p,id:'node/3',location_quality:'exact'};
 const result=deduplicateNearby([p,mapped,{...p,id:'cypharm/2'}]);
 assert.equal(result.length,2);
 assert.ok(result.some(x=>x.id==='cypharm/1'));
 assert.ok(result.some(x=>x.id==='cypharm/2'));
});

test('pharmacy centroid does not produce a misleading nearest distance',()=>{
 const fix={lat:34.92,lon:33.62};
 const point={...fix,category:'pharmacy'};
 assert.equal(defensibleDistance({...point,location_quality:'approximate'},fix),null);
 assert.equal(defensibleDistance({...point,category:'duty',location_quality:'approximate'},fix),null);
 assert.equal(defensibleDistance({...point,lat:null,location_quality:'unlocated'},fix),null);
 assert.equal(defensibleDistance({...point,location_quality:'exact'},fix),0);
 assert.ok(defensibleDistance({...point,lat:34.921,location_quality:'address_point'},fix)>0);
});

test('nationwide civic and health centroids are not valid ranked locations',()=>{
 const fix={lat:34.92,lon:33.62};
 for(const category of ['hospital','clinic','police','post_office','fire_station','townhall','courthouse','citizen_service']){
  const p={...fix,category,id:'node/1',location_quality:' APPROXIMATE '};
  assert.equal(defensibleDistance(p,fix),null,category);
  assert.equal(directoryEligible(p),false,category);
  assert.equal(defensibleDistance({...p,location_quality:' Unlocated '},fix),null,category);
  assert.equal(directoryEligible({...p,location_quality:'mapped'}),true,category);
 }
});

test('directory retains explicitly unlocated official municipal and court addresses only',()=>{
 const p={id:'municipal/office',category:'townhall',location_quality:'unlocated',lat:null,lon:null,address:'Street 10'};
 assert.equal(directoryEligible(p),true);
 assert.equal(directoryEligible({...p,id:'gov/court',category:'courthouse'}),true);
 assert.equal(directoryEligible({...p,id:'node/office'}),false);
 assert.equal(directoryEligible({...p,category:'hospital'}),false);
 assert.equal(directoryEligible({...p,lat:35,lon:33}),false);
 assert.equal(directoryEligible({...p,address:' '}),false);
});

test('case/space quality cannot disguise a centroid during identity reconciliation',()=>{
 assert.equal(deduplicateNearby([a,{...a,id:'node/2',location_quality:' APPROXIMATE '}]).length,2);
});

test('quarantine only exact disputed OSM feature, not the official registration or nearby businesses',()=>{
 const old={id:'node/4436087989',name:'Papadouri Annita',category:'pharmacy',lat:35.1586291,lon:33.3624163,location_quality:'mapped'};
 const registry={...old,id:'cypharm/797',location_quality:'approximate',address:'25is Martiou 20B'};
 const verifiedOther={...old,id:'node/other',name:'Different pharmacy'};
 assert.equal(isDisplayable(old),false);
 assert.equal(isDisplayable(registry),true);
 assert.equal(defensibleDistance(old,{lat:35.1586,lon:33.3624}),null);
 assert.deepEqual(deduplicateNearby([old,registry,verifiedOther]).map(p=>p.id),['cypharm/797','node/other']);
});
