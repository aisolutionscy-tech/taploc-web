import test from 'node:test';
import assert from 'node:assert/strict';
import { directionsDestination } from '../test-lab/engine.mjs';

test('ordinary mapped points route by coordinates; address points and centroids by verified address',()=>{
 const base={id:'node/1',category:'pharmacy',lat:34.1,lon:33.2,name:'Service',address:'Official address'};
 for(const quality of ['exact','mapped',null,' EXACT '])assert.equal(directionsDestination({...base,location_quality:quality}),'34.1,33.2');
 for(const quality of ['approximate','address_point',' APPROXIMATE '])assert.equal(directionsDestination({...base,location_quality:quality}),'Service, Official address');
 assert.equal(directionsDestination({...base,location_quality:'address_point',address:'  '}),null);
 assert.equal(directionsDestination({...base,location_quality:'mapped',address:null}),'34.1,33.2');
});

test('missing or malformed coordinates never become a fabricated (0,0) destination',()=>{
 const base={id:'node/1',category:'atm',location_quality:'exact'};
 for(const [lat,lon] of [[null,null],[null,33],[34,null],['34','33'],['',''],[NaN,33],[91,33],[34,181]]){
  assert.equal(directionsDestination({...base,lat,lon}),null);
  assert.equal(directionsDestination({...base,lat,lon,address:'A street'}),null);
 }
 assert.equal(directionsDestination({...base,lat:0,lon:0}),'0,0');
});

test('only explicit official address-only civic rows get unlocated directory navigation',()=>{
 const base={id:'gov/1',category:'courthouse',lat:null,lon:null,location_quality:'unlocated',name:'Paphos District Court',address:'Corner of Neophytou & Nicou Nikolaide, 8100 Paphos'};
 assert.equal(directionsDestination(base),'Paphos District Court, Corner of Neophytou & Nicou Nikolaide, 8100 Paphos');
 assert.ok(directionsDestination({...base,id:'municipal/office',category:'townhall'}));
 assert.equal(directionsDestination({...base,id:'node/office',category:'townhall'}),null);
 assert.equal(directionsDestination({...base,category:'hospital'}),null);
 assert.equal(directionsDestination({...base,lat:34.1,lon:33.2}),null);
 assert.equal(directionsDestination({...base,address:null}),null);
});

test('dated duty stays navigable by address without pretending nonexact points are exact',()=>{
 const base={category:'duty',name:'Pharmacy',address:'Street 10',lat:35,lon:33};
 assert.equal(directionsDestination({...base,location_quality:'exact'}),'35,33');
 for(const quality of ['mapped','approximate','address_point','unlocated',null])
  assert.equal(directionsDestination({...base,location_quality:quality}),'Pharmacy, Street 10');
 assert.equal(directionsDestination({...base,lat:null,lon:null,location_quality:'exact'}),'Pharmacy, Street 10');
 assert.equal(directionsDestination({...base,lat:null,lon:null,address:null,location_quality:'unlocated'}),null);
});

test('disputed pharmacy point cannot be used as navigation destination',()=>{
 assert.equal(directionsDestination({id:'node/4436087989',category:'pharmacy',name:'Papadouri Annita',lat:35.1586291,lon:33.3624163,location_quality:'mapped'}),null);
});
