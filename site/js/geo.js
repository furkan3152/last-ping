// Kilometres around a point. The same formulas as src/lastping/geo.py.
export const EARTH_KM = 6371;
const RAD = Math.PI / 180;

export function offsetKm(lat0, lon0, lat, lon) {
  const p0 = lat0 * RAD, p = lat * RAD;
  const dl = (((lon - lon0 + 180) % 360 + 360) % 360 - 180) * RAD;
  const h = Math.sin((p - p0) / 2) ** 2 + Math.cos(p0) * Math.cos(p) * Math.sin(dl / 2) ** 2;
  const dist = 2 * EARTH_KM * Math.asin(Math.sqrt(Math.min(h, 1)));
  const y = Math.sin(dl) * Math.cos(p);
  const x = Math.cos(p0) * Math.sin(p) - Math.sin(p0) * Math.cos(p) * Math.cos(dl);
  const r = Math.hypot(x, y);
  return r > 0 ? [y * dist / r, x * dist / r] : [0, 0];
}

export function moveKm(lat0, lon0, east, north) {
  const p0 = lat0 * RAD, d = Math.hypot(east, north);
  if (d === 0) return [lat0, lon0];
  const c = d / EARTH_KM;
  const p = Math.asin(Math.max(-1, Math.min(1, Math.cos(c) * Math.sin(p0) + north / d * Math.sin(c) * Math.cos(p0))));
  const dl = Math.atan2(east / d * Math.sin(c), Math.cos(p0) * Math.cos(c) - north / d * Math.sin(p0) * Math.sin(c));
  return [p / RAD, ((lon0 + dl / RAD + 180) % 360 + 360) % 360 - 180];
}

export const km = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

export function place(lat, lon) {
  const one = (v, pos, neg) => {
    const a = Math.abs(v), d = Math.floor(a), m = (a - d) * 60;
    return `${d}°${m.toFixed(1).padStart(4, "0")}′${v < 0 ? neg : pos}`;
  };
  return `${one(lat, "N", "S")} ${one(lon, "E", "W")}`;
}
