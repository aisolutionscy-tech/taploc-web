// Pure helpers: no network requests and no user data is stored.
export const MAX_AGE_MS = 30_000;
export const MAX_ACCURACY_METERS = 250;

export function inspectPosition(position, now = Date.now()) {
  const c = position?.coords;
  const lat = c?.latitude, lon = c?.longitude;
  if (!Number.isFinite(lat) || lat < -90 || lat > 90 ||
      !Number.isFinite(lon) || lon < -180 || lon > 180) {
    return { ok: false, reason: "invalid" };
  }
  const timestamp = position.timestamp;
  if (!Number.isFinite(timestamp) || timestamp > now + 5_000 ||
      now - timestamp > MAX_AGE_MS) {
    return { ok: false, reason: "stale" };
  }
  if (!Number.isFinite(c.accuracy) || c.accuracy <= 0 ||
      c.accuracy > MAX_ACCURACY_METERS) {
    return { ok: false, reason: "inaccurate" };
  }
  return { ok: true, latitude: lat, longitude: lon, accuracy: c.accuracy, timestamp };
}

export function googleMapsURL(latitude, longitude) {
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
      Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
    throw new RangeError("Invalid coordinates");
  }
  return `https://www.google.com/maps/search/?api=1&query=${latitude.toFixed(6)}%2C${longitude.toFixed(6)}`;
}


/**
 * Public, static TapLoc receiver. Coordinates are in the fragment, not HTTP path
 * or query parameters, so GitHub Pages never receives them in the page request.
 * The person opening the link explicitly sends them to Apple/Google Maps.
 */
export const SMART_LOCATION_PAGE = "https://aisolutionscy-tech.github.io/taploc-web/location.html";

export function validCoordinates(latitude, longitude) {
  return Number.isFinite(latitude) && Math.abs(latitude) <= 90 &&
         Number.isFinite(longitude) && Math.abs(longitude) <= 180;
}

export function smartLocationURL(latitude, longitude) {
  if (!validCoordinates(latitude, longitude)) throw new RangeError("Invalid coordinates");
  return `${SMART_LOCATION_PAGE}#${latitude.toFixed(6)},${longitude.toFixed(6)}`;
}

export function parseSmartFragment(fragment) {
  if (typeof fragment !== "string" ||
      !/^#-?\d{1,2}(?:\.\d{1,6})?,-?\d{1,3}(?:\.\d{1,6})?$/.test(fragment)) {
    return null;
  }
  const [latitude, longitude] = fragment.slice(1).split(",").map(Number);
  return validCoordinates(latitude, longitude) ? { latitude, longitude } : null;
}

export function mapDestinations(latitude, longitude) {
  if (!validCoordinates(latitude, longitude)) throw new RangeError("Invalid coordinates");
  const coord = `${latitude.toFixed(6)},${longitude.toFixed(6)}`;
  return {
    apple: `https://maps.apple.com/?ll=${encodeURIComponent(coord)}&q=Shared%20Location`,
    google: googleMapsURL(latitude, longitude),
    waze: `https://waze.com/ul?ll=${encodeURIComponent(coord)}&navigate=yes`
  };
}

export function preferredMap(userAgent) {
  return /iPhone|iPad|iPod/i.test(userAgent) || /Macintosh.*Mobile/i.test(userAgent) ? "apple" : "google";
}

/** One plain-text share payload with three independent links. No TapLoc URL. */
export function shareMapMessage(latitude, longitude, heading = "Here is my current location:") {
  const { google, apple, waze } = mapDestinations(latitude, longitude);
  return `${heading.trim()}\n\nGoogle Maps:\n${google}\n\nApple Maps:\n${apple}\n\nWaze:\n${waze}`;
}
