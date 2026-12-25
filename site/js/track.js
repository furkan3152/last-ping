// From a file of positions to the exact input of a model. The same rules as src/lastping/package.py.
import { offsetKm, moveKm } from "./geo.js";

const HOUR = 3600, HOURS = 120, NEAR = 0.5, MIN_TRACK = 24, DAY_AGO = [12, 36], MAX_STEP = 20, MIN_MOVE = 3, MAX_DAY = 260;
const WIND_HOURS = Array.from({ length: 33 }, (_, i) => -120 + 6 * i);
const PATCH = [-80, -40, 0, 40, 80];

export class TrackProblem extends Error {}

// --- reading -----------------------------------------------------------------------------

export function parseTrack(text) {
  const body = text.replace(/^\uFEFF/, "").trim();
  if (!body) throw new TrackProblem("The file is empty.");
  const points = body.startsWith("<") ? fromGpx(body) : fromTable(body);
  points.sort((a, b) => a.t - b.t);
  const clean = points.filter((p, i) => i === 0 || p.t > points[i - 1].t);
  if (clean.length < 2) throw new TrackProblem("At least two positions with different times are needed.");
  return clean;
}

function fromGpx(text) {
  const xml = new DOMParser().parseFromString(text, "text/xml");
  const points = [...xml.querySelectorAll("trkpt, rtept, wpt")].map(p => ({
    t: Date.parse(p.querySelector("time")?.textContent ?? "") / 1000, lat: +p.getAttribute("lat"), lon: +p.getAttribute("lon") }));
  const good = points.filter(valid);
  if (!good.length) throw new TrackProblem("This GPX file has no points with a time.");
  return good;
}

const valid = p => Number.isFinite(p.t) && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 360;

function fromTable(text) {
  const lines = text.split(/\r?\n/).filter(l => l.trim() && !l.startsWith("#"));
  const sep = [";", "\t", ","].find(s => lines[0].includes(s)) ?? /\s{2,}/;
  const cells = lines.map(l => split(l, sep).map(c => c.trim()));
  const number = c => Number(c.replace(",", "."));
  const named = (...names) => cells[0].findIndex(c => names.some(n => c.toLowerCase().replace(/[^a-z]/g, "").startsWith(n)));
  let [t, day, lat, lon] = [named("time", "utc", "hour"), named("date", "day"), named("lat"), named("lon", "lng")];
  let rows = cells;
  if (lat >= 0 && lon >= 0 && (t >= 0 || day >= 0)) rows = cells.slice(1);
  else if (cells[0].length >= 3 && Number.isFinite(number(cells[0][1]))) [t, day, lat, lon] = [0, -1, 1, 2];
  else throw new TrackProblem("I cannot read these lines. Each line needs the time, the latitude and the longitude as decimal numbers, like this: 2026-12-24 18:30, 44.115, -67.472. If your table has more columns, name them in the first line: time, latitude, longitude.");
  if (/^degree/i.test(rows[0]?.[lat])) rows = rows.slice(1);                                          // NOAA writes the units into the second line
  const first = rows[0] ?? [], alone = [t, day].find(k => k >= 0 && HAS_HOUR.test(first[k]) && Number.isFinite(toSeconds(first[k])));
  const when = c => alone !== undefined ? c[alone] : [day, t].filter(k => k >= 0).map(k => c[k]).join(" ");      // date and time in two columns
  const points = [];
  for (const [i, c] of rows.entries()) {
    const p = { t: toSeconds(when(c)), lat: number(c[lat] ?? ""), lon: number(c[lon] ?? "") };
    if (c[lat] === "" || c[lon] === "") continue;
    if (!Number.isFinite(p.t)) throw new TrackProblem(`The time "${when(c)}" is not clear. Write times like 2026-12-24 18:30, in UTC.`);
    if (!valid(p)) throw new TrackProblem(`Line ${i + 1 + cells.length - rows.length} has no position that I can read. Write latitude and longitude as decimal numbers, like 44.115 and -67.472.`);
    points.push(p);
  }
  if (points.length && !rows.some(c => HAS_HOUR.test(when(c))))
    throw new TrackProblem("The times in this file have no hour. Write times like 2026-12-24 18:30, in UTC.");
  return points;
}

// A comma inside quotes belongs to the number: "34,62".
function split(line, sep) {
  if (typeof sep !== "string" || !line.includes('"')) return line.split(sep);
  return line.split('"').flatMap((part, i) => i % 2 ? [part] : part.split(sep).flatMap((c, k) => k ? [null, c] : [c]))
    .reduce((out, c) => { if (c === null) out.push(""); else out[out.length - 1] += c; return out; }, [""]);
}

const HAS_HOUR = /\d{1,2}:\d{2}|^\d{9,13}(\.\d+)?$/;

function toSeconds(text = "") {
  if (/^\d{9,10}(\.\d+)?$/.test(text)) return +text;
  if (/^\d{12,13}$/.test(text)) return +text / 1000;
  const m = text.replace(/^(\d{1,2})\.(\d{1,2})\.(\d{4})/, "$3-$2-$1")                             // 24.12.2026 is the day first everywhere
    .match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ]+(\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?)?\s*(Z|UTC|[+-]\d{2}:?\d{2})?$/i);
  if (!m) return NaN;
  const [, y, mo, d, h = 0, mi = 0, s = 0, zone] = m;
  const shift = /^[+-]/.test(zone ?? "") ? (+zone.slice(1, 3) * 60 + +zone.slice(-2)) * (zone[0] === "-" ? -1 : 1) : 0;
  return Date.UTC(y, mo - 1, d, h, mi, s) / 1000 - shift * 60;
}

// --- one hour, one position ------------------------------------------------------------------

export function toCase(points) {
  const last = points.at(-1);
  const all = points.filter(q => q.t >= last.t - (HOURS + 1) * HOUR)
    .map(q => { const [e, n] = offsetKm(last.lat, last.lon, q.lat, q.lon); return { t: q.t, e, n }; });
  const p = withoutGlitches(all), ship = new TrackProblem("This moves faster than anything drifts. Was it on board a ship?");
  const track = [], ok = [];
  let k = p.length - 1;
  for (let h = 0; h <= HOURS; h++) {
    const t = last.t - h * HOUR;
    while (k > 0 && p[k - 1].t >= t) k--;                     // first point at or after t
    const b = p[k], a = p[Math.max(k - 1, 0)];
    const known = t >= p[0].t - 1 && Math.min(Math.abs(b.t - t), Math.abs(a.t - t)) <= NEAR * HOUR;
    const f = b.t > a.t && t < b.t ? (t - a.t) / (b.t - a.t) : 1;
    ok.push(known ? 1 : 0);
    track.push(known ? [a.e + (b.e - a.e) * f, a.n + (b.n - a.n) * f] : [0, 0]);
  }
  const hours = ok.flatMap((v, h) => v ? [h] : []), day = hours.reduce((a, b) => Math.abs(b - 24) < Math.abs(a - 24) ? b : a);
  if (hours.at(-1) < MIN_TRACK || day < DAY_AGO[0] || day > DAY_AGO[1])
    throw p.length < all.length / 2 ? ship : new TrackProblem("The model needs at least one day of track before the last ping, with at least one report about a day before it.");
  if (Math.hypot(...track[day]) > MAX_DAY * day / 24) throw ship;
  const far = hours.filter(h => h <= 48).at(-1);
  if (Math.hypot(...track[far]) * 48 / far < MIN_MOVE) throw new TrackProblem("This track hardly moves. It looks moored or ashore, not adrift.");
  const gaps = p.slice(1).map((q, i) => (q.t - p[i].t) / HOUR).sort((a, b) => a - b);
  return { time: last.t, lat: last.lat, lon: last.lon, track, ok, every: gaps[gaps.length >> 1] };      // hours between two reports
}

function withoutGlitches(p) {
  const reach = (a, b) => Math.hypot(a.e - b.e, a.n - b.n) <= MAX_STEP * Math.max((b.t - a.t) / HOUR, 1);
  if (p.every((q, i) => i === 0 || reach(p[i - 1], q))) return p;
  const kept = [p.at(-1)];
  for (let i = p.length - 2; i >= 0; i--) if (reach(p[i], kept[0])) kept.unshift(p[i]);
  return kept;
}

// --- the model's input ----------------------------------------------------------------------------

export function toInputs(c, worlds) {
  // the newest world that covers a moment knows its winds best
  const windAt = (t, lat, lon) => (worlds.find(w => w.covers(t)) ?? (t < worlds.at(-1).midnight ? worlds.at(-1) : worlds[0])).windAt(t, lat, lon);
  const known = c.track.map((q, h) => [h, q]).filter(([h]) => c.ok[h]);
  const wind = WIND_HOURS.flatMap(h => {
    const back = Math.max(0, Math.min(known.at(-1)[0], -h));
    let k = 0;
    while (k < known.length - 2 && known[k + 1][0] < back) k++;
    const [[h0, a], [h1, b]] = [known[k], known[Math.min(k + 1, known.length - 1)]];
    const f = h1 > h0 ? (back - h0) / (h1 - h0) : 0;
    const [lat, lon] = moveKm(c.lat, c.lon, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f);
    return windAt(c.time + h * HOUR, lat, lon);
  });
  const from = worlds.find(w => w.midnight <= c.time) ?? worlds.at(-1);                // currents as known before the last ping
  const current = new Float32Array(4 * 5 * 5 * 2), currentOk = new Float32Array(4 * 5 * 5);
  const satellite = new Float32Array(5 * 5 * 2), satelliteOk = new Float32Array(5 * 5);
  PATCH.forEach((n, j) => PATCH.forEach((e, i) => {
    const [lat, lon] = moveKm(c.lat, c.lon, e, n), k = j * 5 + i;
    const a = from.at(from.current, 0, lat, lon), b = from.at(from.satellite, 0, lat, lon);
    if (a) { current.set(a, k * 2); currentOk[k] = 1; }
    if (b) { satellite.set(b, k * 2); satelliteOk[k] = 1; }
  }));
  return {
    track: [Float32Array.from(c.track.flat()), [1, 121, 2]], track_ok: [Float32Array.from(c.ok), [1, 121]],
    wind: [Float32Array.from(wind), [1, 33, 2]], current: [current, [1, 4, 5, 5, 2]], current_ok: [currentOk, [1, 4, 5, 5]],
    satellite: [satellite, [1, 5, 5, 2]], satellite_ok: [satelliteOk, [1, 5, 5]], place: [Float32Array.from([c.lat, c.lon, 0]), [1, 3]],
  };
}
