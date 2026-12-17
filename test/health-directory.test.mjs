import test from 'node:test';
import assert from 'node:assert/strict';
import { matchPublicHospitals } from '../test-lab/health-directory.mjs';

test('public hospital name agreement does not verify a padded approximate/unlocated position',()=>{
 const base={id:'node/test',category:'hospital',name:'Nicosia General Hospital',lat:35.1,lon:33.36};
 for(const q of ['approximate',' APPROXIMATE ',' Unlocated ']){
  const n=matchPublicHospitals([{...base,location_quality:q}]).find(r=>r.id==='shso/nicosia');
  assert.equal(n.lat,null);
  assert.equal(n.location_quality,'unlocated');
  assert.equal(n.candidate_count,0);
 }
 const n=matchPublicHospitals([{...base,location_quality:'mapped'}]).find(r=>r.id==='shso/nicosia');
 assert.equal(n.lat,35.1);
 assert.equal(n.location_quality,'mapped');
});
