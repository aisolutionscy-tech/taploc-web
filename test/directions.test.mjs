import test from 'node:test';
import assert from 'node:assert/strict';
import { directionsDestination } from '../test-lab/engine.mjs';

test('directions use exact coordinates only for exact verified points',()=>{
 assert.equal(directionsDestination({lat:34.1,lon:33.2,location_quality:'exact',address:'Ignored'}),'34.1,33.2');
 assert.equal(directionsDestination({lat:34.1,lon:33.2,location_quality:'approximate',name:'Service',address:'Official address'}),'Service, Official address');
});

test('address-only public services get navigation without a fabricated coordinate',()=>{
 assert.equal(directionsDestination({category:'courthouse',lat:null,lon:null,location_quality:'unlocated',name:'Paphos District Court',address:'Corner of Neophytou & Nicou Nikolaide, 8100 Paphos'}),'Paphos District Court, Corner of Neophytou & Nicou Nikolaide, 8100 Paphos');
 assert.equal(directionsDestination({name:'Unknown',lat:null,lon:null,location_quality:'unlocated'}),null);
});
