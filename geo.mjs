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
