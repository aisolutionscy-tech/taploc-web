import test from 'node:test';
import assert from 'node:assert/strict';
import { googleMapsURL, inspectPosition, smartLocationURL, parseSmartFragment, mapDestinations, preferredMap, shareMapMessage } from '../geo.mjs';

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

test('smart shared links keep valid coordinates only in the URL fragment', () => {
  const url = smartLocationURL(35.185566, 33.382276);
  assert.equal(url, 'https://aisolutionscy-tech.github.io/taploc-web/location.html#35.185566,33.382276');
  const parsed = new URL(url);
  assert.equal(parsed.search, '');
  assert.equal(parsed.pathname, '/taploc-web/location.html');
  assert.equal(parsed.hash, '#35.185566,33.382276');
  assert.deepEqual(parseSmartFragment(parsed.hash), {latitude:35.185566,longitude:33.382276});
});
test('reject invalid, malformed and injected location fragments', () => {
  for (const fragment of ['', '#', '#91,0', '#0,-181', '#NaN,1', '#1e3,1',
    '#35.1,33.1<script>', '#35.1,33.1?x=y', '#35.1234567,33', '# 35,33']) {
    assert.equal(parseSmartFragment(fragment), null, fragment);
  }
  assert.throws(() => smartLocationURL(Infinity, 1));
  assert.throws(() => smartLocationURL(91, 1));
});
test('map destinations use the correct providers and encoded coordinates', () => {
  const links = mapDestinations(35.185566,33.382276);
  assert.equal(links.apple, 'https://maps.apple.com/?ll=35.185566%2C33.382276&q=Shared%20Location');
  assert.equal(links.google, googleMapsURL(35.185566,33.382276));
  assert.equal(preferredMap('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)'), 'apple');
  assert.equal(preferredMap('Mozilla/5.0 (Linux; Android 16; OnePlus)'), 'google');
});

test('three clickable links in one message with no GitHub dependency', () => {
  const message = shareMapMessage(34.921574,33.592730);
  assert.equal((message.match(/https:\/\//g)||[]).length,3);
  assert.equal(message.includes('github'),false);
  assert.equal(message, [
    'Here is my current location:', '',
    'Google Maps:', 'https://www.google.com/maps/search/?api=1&query=34.921574%2C33.592730', '',
    'Apple Maps:', 'https://maps.apple.com/?ll=34.921574%2C33.592730&q=Shared%20Location', '',
    'Waze:', 'https://waze.com/ul?ll=34.921574%2C33.592730&navigate=yes'
  ].join('\n'));
  assert.equal(shareMapMessage(34.921574,33.592730,'Εδώ είναι η τοποθεσία μου:').startsWith('Εδώ είναι η τοποθεσία μου:'),true);
  assert.throws(() => shareMapMessage(100,0));
});
