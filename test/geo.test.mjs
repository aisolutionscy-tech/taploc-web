import test from 'node:test';
import assert from 'node:assert/strict';
import { googleMapsURL, inspectPosition } from '../geo.mjs';

const now = Date.now();
const fix = (lat, lon, accuracy=12, timestamp=now) => ({
  coords: {latitude:lat, longitude:lon, accuracy}, timestamp
});
test('a fresh precise GPS fix is valid', () => {
  const r = inspectPosition(fix(35.18, 33.36), now);
  assert.equal(r.ok, true);
  assert.equal(r.accuracy, 12);
});
test('old, future, imprecise and malformed fixes are rejected', () => {
  assert.equal(inspectPosition(fix(35,33,12,now-31000),now).reason,'stale');
  assert.equal(inspectPosition(fix(35,33,12,now+6000),now).reason,'stale');
  assert.equal(inspectPosition(fix(35,33,500),now).reason,'inaccurate');
  assert.equal(inspectPosition(fix(91,33),now).reason,'invalid');
  assert.equal(inspectPosition(fix(NaN,33),now).reason,'invalid');
});
test('universal maps link is deterministic and encoded', () => {
  assert.equal(googleMapsURL(35.1855673,33.3822752),
    'https://www.google.com/maps/search/?api=1&query=35.185567%2C33.382275');
  assert.throws(()=>googleMapsURL(100,33));
});
test('accuracy and age limits accept boundary values', () => {
  assert.equal(inspectPosition(fix(-90,-180,250,now-30000),now).ok, true);
  assert.equal(inspectPosition(fix(90,180,251,now),now).reason, 'inaccurate');
});
