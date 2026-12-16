import test from 'node:test';
import assert from 'node:assert/strict';
import {reconcileCourts} from '../test-lab/court-locations.mjs';

const officialSource='https://www.data.gov.cy/el/dataset/katalogos-me-stoiheia-epikoinonias-gia-ta-dikastiria-stin-kypro';
const rows=[
 ['Supreme Court of Cyprus','Charalambos Mouskos Street 1404 Nicosia'],
 ['Supreme Constiturional Court of Cyprus','Charalambos Mouskos Street 1404 Nicosia'],
 ['Administrative Court','Charalambos Mouskos Street 1405 Nicosia'],
 ['Nicosia District Court','Charalambos Mouskos Street 1405 Nicosia'],
 ['Kerynia District Court','Charalambos Mouskos Street 1405 Nicosia'],
 ['Nicosia Rent Control Court','Charalambos Mouskos Street 1405 Nicosia'],
 ['Limassol District Court','8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619'],
 ['Limassol Rent Control Court','8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619'],
 ['Limassol Industrial Dispute Tribunal','8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619'],
 ['Limassol Family Court','8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619'],
 ['Famagusta District Court','83 Megalou Alexandrou str., 5290 Paralimni'],
 ['Famagusta Family Court','83 Megalou Alexandrou str., 5290 Paralimni']
].map(([name,address],i)=>({id:'court/'+i,category:'courthouse',name,address,
 phone:'22000000',lat:null,lon:null,location_quality:'unlocated',source:officialSource}));

test('maps all and only the twelve explicitly reviewed services at four shared official sites',()=>{
 const mapped=reconcileCourts(rows);
 assert.equal(mapped.length,12);
 assert.ok(mapped.every(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)));
 assert.equal(new Set(mapped.map(p=>p.map_source_id)).size,4);
 assert.equal(new Set(mapped.map(p=>p.id)).size,12,'co-located services retain distinct official identities');
 assert.ok(mapped.every(p=>p.source===officialSource&&p.location_quality==='mapped'));
 assert.equal(mapped.filter(p=>p.map_source_id==='way/207051214').length,2);
 assert.equal(mapped.filter(p=>p.map_source_id==='way/207051247').length,4);
 assert.equal(mapped.filter(p=>p.map_source_id==='node/2739127493').length,4);
 assert.equal(mapped.filter(p=>p.map_source_id==='node/12443780409').length,2);
});

test('does not inherit a site from address alone or from a conflicting address',()=>{
 const wrongName={...rows[0],id:'wrong-name',name:'Unreviewed Court'};
 const wrongAddress={...rows[0],id:'wrong-address',address:'Charalambos Mouskos Street 1405 Nicosia'};
 const otherCategory={...rows[0],id:'other',category:'townhall'};
 for(const p of reconcileCourts([wrongName,wrongAddress,otherCategory])){
  assert.equal(p.lat,null);assert.equal(p.lon,null);
  assert.equal(p.location_quality,'unlocated');
  assert.equal(p.map_source_id,undefined);
 }
});
