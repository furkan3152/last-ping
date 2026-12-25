// Positions of one or many trackers, from the tables that data centres and makers of trackers hand out, or from GPX. src/lastping/tables.py reads the same tables,
// and site/tests/tables.json holds both to it. What can be read in two ways is refused: a map from a wrong track is worse than none.
import { offsetKm } from "./geo.js";

export class TrackProblem extends Error {}

const list = text => new Set(text.split(" "));
const CUTS = [";", "\t", ",", /\s+/, /\s{2,}/], LAT = /^lat(itud[a-z]*)?$/, LON = /^(lon(g|gitud[a-z]*)?|lng)$/, EMPTY = /^(|nan|null|none|n\/?a|mm|-+|-?9{3,}(\.\d*)?)$/i;
const TIME = list("time timestamp date datetime day utc gmt epoch recorded reported observed fecha datum"), OF_DAY = list("time hour utc gmt hora heure zeit");
const NAME = list("id device buoy platform tracker name code drifter instrument wmo ref tag track trajectory mmsi imei esn spotter station unit asset serial vessel ship boat beacon glider float identifier");
const NO_NAME = list("event type model program status class hex parent country project user format file satellite sensor taxon study section record row point pt fix position location");
// Columns of the same kind that mean something else: the place of the launch, the error, the time at which a server heard of it.
const ODD = list("prev previous next start end first last deploy deploying deployment lost err error std approx approximate proj delta 2 msg message server received sent created update updated upload zone");
const ELSEWHERE = /\b(local|[ecmp][sd]t|ces?t|ees?t|wes?t|bst|ist|jst)\b/i;
const MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split(" ");
const NUMBERS = "Write latitude and longitude as decimal numbers, like 44.115 and -67.472.", TIMES = "Write times like 2026-12-24 18:30, in UTC.";
const HOW = "Each line needs the time, the latitude and the longitude as decimal numbers, like this: 2026-12-24 18:30, 44.115, -67.472. If your table has more columns, name them in the first line: time, latitude, longitude.";
const stop = text => { throw new TrackProblem(text); };

// UTF-8, UTF-16 where the file says so, or else what Windows writes.
export function decode(buffer) {
  const bytes = new Uint8Array(buffer), wide = { 0xfeff: "utf-16le", 0xfffe: "utf-16be" }[bytes[0] | bytes[1] << 8];
  if (wide) return new TextDecoder(wide).decode(bytes);
  try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { return new TextDecoder("windows-1252").decode(bytes); }
}

// All tracks of a file, as a Map from the name of a tracker to its positions { t, lat, lon }, the oldest first. Its `zone` is false when the file does not say in which
// time zone it was written. Then its times are read as UTC.
export function readTracks(text) {
  const start = text.replace(/^\uFEFF/, "").trimStart();
  if (!start) stop("The file is empty.");
  if (/^[{[]/.test(start)) stop("This is no table. Please save the positions as CSV or GPX.");
  const { rows, zone } = start.startsWith("<") ? { rows: fromGpx(start), zone: true } : fromTable(text.replace(/^\uFEFF/, "")), tracks = new Map();
  for (const { name, ...p } of rows.sort((a, b) => a.t - b.t)) {
    if (!tracks.has(name)) tracks.set(name, []);
    tracks.get(name).push(p);
  }
  if (tracks.size === 1 && jumps([...tracks.values()][0]))
    stop("These positions jump between places that are far apart. If the file holds more than one tracker, it needs a column that says which, named id.");
  for (const [name, points] of tracks) tracks.set(name, points.filter((p, i) => !i || p.t > points[i - 1].t));
  return Object.assign(tracks, { zone });
}

// One tracker cannot be at two places at once, nor fly from one to the other. A few bad positions are normal.
function jumps(points) {
  const far = points.filter((p, i) => i && Math.hypot(...offsetKm(points[i - 1].lat, points[i - 1].lon, p.lat, p.lon)) > 1 + 100 * (p.t - points[i - 1].t) / 3600);
  return far.length > points.length / 5;
}

function fromGpx(text) {
  const xml = new DOMParser().parseFromString(text, "text/xml");
  if (!xml.querySelector("gpx")) stop("This is no GPX file. Please save the track as GPX or CSV.");
  const points = ["trkpt", "rtept", "wpt"].map(tag => [...xml.querySelectorAll(tag)]).find(all => all.length) ?? [];                  // marks that somebody has set are no part of a track
  const good = points.map(p => ({ name: "tracker", t: Math.round(Date.parse(p.querySelector("time")?.textContent ?? "") / 1000), lat: +p.getAttribute("lat"), lon: +p.getAttribute("lon") }));
  return good.some(p => p.t && valid(p)) ? good.filter(p => p.t && valid(p)) : stop("This GPX file has no points with a time.");
}

const valid = p => Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 360;

function fromTable(text) {
  const lines = text.split(/\r\n|\n|\r/).map((line, i) => ({ line, n: i + 1 })).filter(l => l.line.trim());
  const { names, lat, lon, rows } = heading(lines) ?? nameless(lines);
  const there = rows.filter(r => ![lat, lon].some(k => EMPTY.test(r.cells[k] ?? "")) && !words(r.cells[lat]).some(w => LAT.test(w)));          // some files repeat their first line in the middle
  const halves = there.length && /^[NS]$/i.test(there[0].cells[lat + 1]) && /^[EW]$/i.test(there[0].cells[lon + 1]);        // north or south in a column of its own
  const places = there.map(r => {
    const p = { ...r, lat: degrees(r.cells[lat], "NS", halves && r.cells[lat + 1]), lon: degrees(r.cells[lon], "EW", halves && r.cells[lon + 1]) };
    if (names && r.cells.filter(Boolean).length > names.length && [lat, lon].every(k => /^[-+]?\d+$/.test(r.cells[k])))
      stop(`Line ${r.n} has more columns than the first line. If your numbers have a decimal comma, put semicolons between the columns.`);
    return valid(p) ? p : stop(`Line ${r.n} has no position that I can read. ${NUMBERS}`);
  }).filter(p => p.lat || p.lon);                                        // zero and zero is what a tracker says that does not know where it is
  if (!places.length) stop("There is no position in this table.");
  if (names && !halves && !/^[EW]|[EW]$/i.test(places[0].cells[lon]) && /\b(w|west\w*|ouest|oeste)\b/i.test(apart(names[lon])))
    stop(`The column "${names[lon]}" may count its degrees to the west. Here west is negative: write -67.472 for 67.472° west, and name the column longitude.`);
  const { when, zone } = clock(names ?? ["time"], places), who = names ? speaker(names, places) : () => "tracker";
  return { rows: places.map(p => ({ name: who(p), t: when(p), lat: p.lat, lon: p.lon })).filter(p => p.t !== null), zone };
}

// --- the columns -----------------------------------------------------------------------------

// The line with the names of the columns, which is not always the first one, and the rows below it.
function heading(lines) {
  let failed;
  for (const [i, { line }] of lines.slice(0, 200).entries()) for (const cut of CUTS) {
    const names = split(line.replace(/^\s*[#%]\s*/, ""), cut), lats = columns(names, LAT), lons = columns(names, LON), [lat, lon] = [lats[0], lons[0]];
    if (!lats.length || !lons.length || lat === lon || names.some(n => /^[-+]?\d+(\.\d+)?[NSEW]?$/i.test(n))) continue;                 // a line with numbers names nothing
    for (const by of [cut, ...CUTS]) {                                   // some files cut their first line in one way and the others in another
      const rows = lines.slice(i + 1).filter(l => !/^\s*[#%]/.test(l.line)).map(l => ({ cells: split(l.line, by), n: l.n }));
      const units = /^(deg|°)/i.test(rows[0]?.cells[lat] ?? "") ? rows.shift().cells : [];                                              // NOAA writes the units into the second line
      const one = rows.find(({ cells }) => (cells.length === names.length || by === cut && typeof by === "string" && cells.length > Math.max(lat, lon))
        && ![lat, lon].some(k => EMPTY.test(cells[k])) && !words(cells[lat]).some(w => LAT.test(w)));
      if (!one || !Number.isFinite(degrees(one.cells[lat], "NS") + degrees(one.cells[lon], "EW"))) { failed ??= one; continue; }
      if (names.map(words).some(w => w.some(x => LAT.test(x)) && w.some(x => /^(min|minutes?|mm)$/.test(x)))) stop(`Degrees and minutes stand in columns of their own. ${NUMBERS}`);
      for (const [a, b] of [lats, lons]) if (b !== undefined && words(names[a]).length > 1) stop(`"${names[a]}" and "${names[b]}" could both be meant. Name the right columns latitude and longitude.`);
      if (/west/i.test(units[lon])) names[lon] += " (west)";
      return { names, lat, lon, rows };
    }
  }
  return failed ? stop(`Line ${failed.n} has no position that I can read. ${NUMBERS}`) : null;
}

// No names at all: time, latitude, longitude. The time may be cut in two.
function nameless(lines) {
  for (const cut of CUTS) {
    const rows = lines.filter(l => !/^\s*[#%]/.test(l.line)).map(l => { const [a, b, ...more] = split(l.line, cut); return { cells: ofDay(b) === null ? [a, b, ...more] : [`${a} ${b}`, ...more], n: l.n }; });
    if (rows.length && valid({ lat: degrees(rows[0].cells[1], "NS"), lon: degrees(rows[0].cells[2], "EW") })) return { names: null, lat: 1, lon: 2, rows };
  }
  return stop(`I cannot read these lines. ${HOW}`);
}

// A comma inside quotes belongs to the number: "34,62".
function split(line, cut) {
  if (typeof cut !== "string") return line.trim().split(cut);
  if (!line.includes('"')) return line.split(cut).map(c => c.trim());
  return line.split('"').flatMap((part, i) => i % 2 ? [part] : part.split(cut).flatMap((c, k) => k ? [null, c] : [c]))
    .reduce((out, c) => { if (c === null) out.push(""); else out[out.length - 1] += c; return out; }, [""]).map(c => c.trim());
}

// "BaseDateTime (UTC)" is base, date, time.
const apart = name => name.replace(/_/g, " ").replace(/([a-z])([A-Z\d])/g, "$1 $2"), words = name => apart(name.replace(/\([^)]*\)?|\[[^\]]*\]?/g, " ")).toLowerCase().match(/[a-z\u0080-\uffff]+|\d+/g) ?? [];

// Which columns can be meant. One with no other word comes first.
function columns(names, form) {
  const all = names.map(words), fit = all.flatMap((w, i) => w.length < 7 && w.some(x => form.test(x)) && !w.some(x => ODD.has(x)) ? [i] : []);
  return fit.sort((a, b) => (all[a].length > 1) - (all[b].length > 1));
}

function degrees(cell = "", halves, letter) {
  const m = cell.replace(",", ".").match(/^([NSEW]?)\s*([-+]?)(\d+(?:\.\d*)?(?:e[-+]?\d+)?)\s*°?\s*([NSEW]?)$/i), half = (m?.[1] || m?.[4] || letter || "").toUpperCase();
  if (!m || half && (m[2] === "-" || !halves.includes(half))) return NaN;
  return +m[3] * (m[2] === "-" || half === halves[1] ? -1 : 1);
}

// --- the time --------------------------------------------------------------------------------

// Says when a line was written: from one column that holds everything, from a date beside a time of day, or from year, month and day apart. The time can be missing: null.
function clock(names, places) {
  const all = names.map(words), has = (i, some) => all[i].some(w => some.has(w)), column = i => places.map(p => p.cells[i] ?? ""), first = i => column(i).find(c => !EMPTY.test(c)) ?? "";
  const fair = all.flatMap((w, i) => has(i, ODD) || ELSEWHERE.test(apart(names[i])) ? [] : [i]), part = text => fair.find(i => has(i, list(text))) ?? -1;
  const dateish = text => moment(text, true) ?? moment(text, false), ready = (parts, f) => ({
    when: p => {
      const said = parts.map(k => p.cells[k]).filter(Boolean).join(" "), t = said ? f(p.cells) : null;
      return t === null || Number.isFinite(t) ? t : stop(`Line ${p.n}: the time "${said}" is not clear. ${TIMES}`);
    },
    zone: parts.some(k => /utc|gmt|epoch|unix/i.test(names[k]) || /\d\s*(z|utc|gmt)$/i.test(first(k)) || !!dateish(first(k))?.zone) });
  const shifted = i => { const [, sign, h, m = 0] = names[i].match(/(?:utc|gmt)\s*([-+])\s*(\d{1,2})(?::?(\d\d))?/i) ?? []; return sign ? (+h * 60 + +m) * +`${sign}60` : 0; };

  const dated = fair.filter(i => has(i, TIME) && dateish(first(i))), hour = fair.find(i => has(i, OF_DAY) && ofDay(first(i)) !== null);
  // The best column says when the tracker was there, not when somebody heard of it. Midnight in every line, beside a time of day, is a date.
  const rank = i => has(i, list("fix position location pos gps")) ? 0 : /utc|gmt/i.test(names[i]) ? 1 : all[i].length === 1 || all[i].join(" ") === "date time" ? 2 : 3;
  const whole = i => column(i).some(c => dateish(c)?.hour), midnight = i => column(i).every(c => !(dateish(c)?.t % 86400));
  const [full] = dated.filter(i => whole(i) && !(hour !== undefined && midnight(i))).sort((a, b) => rank(a) - rank(b)), [date] = dated;
  if (full !== undefined) { const day = dayFirst(column(full)); return ready([full], c => { const m = moment(c[full], day); return m?.hour ? m.t - shifted(full) : NaN; }); }
  if (date !== undefined && hour !== undefined) { const day = dayFirst(column(date)); return ready([date, hour], c => (moment(c[date], day)?.t ?? NaN) + (ofDay(c[hour]) ?? NaN) - shifted(hour)); }
  if (date !== undefined) stop(`The times in this file have no hour. ${TIMES}`);

  const y = part("year yyyy yr yy"), mo = part("month mon mth mo mm"), d = part("day dd dy"), h = part("hour hours hh hr hhmm hrmn"), s = part("second seconds sec ss");
  const mi = fair.find(i => i > h && i !== mo && has(i, list("minute minutes min mn mm"))) ?? -1, doy = fair.filter(i => has(i, list("doy"))).sort((a, b) => has(b, list("pos")) - has(a, list("pos")))[0];
  const value = (c, k) => k < 0 ? 0 : /^\d+(\.\d+)?$/.test(c[k] ?? "") ? +c[k] : NaN, year = c => /^(19|20)\d\d$/.test(c[y]) ? +c[y] : NaN;
  if (y >= 0 && doy !== undefined) return ready([y, doy], c => value(c, doy) >= 367 ? NaN : Math.round(stamp(year(c), 1, 1) + (value(c, doy) - 1) * 86400 + (c[doy].includes(".") ? 0 : h < 0 ? NaN : value(c, h) * 3600 + value(c, mi) * 60)));     // 1 January is day 1
  if (y >= 0 && mo >= 0 && d >= 0 && h >= 0) return ready([y, mo, d, h], c => {
    const v = value(c, h), run = mi < 0 && /^\d{3,4}$/.test(c[h]);                                  // 0930 is one number
    return stamp(year(c), value(c, mo), value(c, d), run ? Math.floor(v / 100) : v, run ? v % 100 : value(c, mi), value(c, s));
  });
  if (y >= 0 && mo >= 0 && d >= 0 && hour !== undefined) return ready([y, mo, d, hour], c => stamp(year(c), value(c, mo), value(c, d)) + (ofDay(c[hour]) ?? NaN));
  if (y < 0 && mo >= 0 && d >= 0) stop(`This table has no column for the year. ${TIMES}`);
  const elsewhere = names.find((n, i) => has(i, TIME) && ELSEWHERE.test(apart(n))), odd = fair.find(i => has(i, TIME) && first(i));
  if (elsewhere) stop(`The column "${elsewhere}" is not in UTC. ${TIMES}`);
  if (odd !== undefined) stop(`Line ${places.find(p => p.cells[odd] === first(odd)).n}: the time "${first(odd)}" is not clear. ${TIMES}`);
  return stop(`I find no column with the time in this table. ${HOW}`);
}

function stamp(y, mo, d, h = 0, mi = 0, s = 0) {
  const day = Date.UTC(y, mo - 1, d);
  return new Date(day).getUTCDate() === d && new Date(day).getUTCMonth() === mo - 1 && h <= 24 && mi < 60 && s <= 60 ? day / 1000 + h * 3600 + mi * 60 + s : NaN;       // there is no 31 February
}

// A date: seconds since 1970, does it have a time of day, and a time zone? `day` says of 12/11/2026 whether the day stands first.
function moment(text, day) {
  const sound = (t, hour, zone) => Number.isFinite(t) ? { t: Math.round(t), hour, zone } : null;
  let m = text.match(/^((?:19[7-9]|20\d)\d)(\d\d)(\d\d)(?:[T ]?(\d\d)(?:(\d\d)(\d\d)?)?(?:\.\d+)?Z?)?$/);
  const run = m && sound(stamp(...m.slice(1).map(v => +(v ?? 0))), m[4] !== undefined, text.endsWith("Z"));                                                  // 20261224, 202612241830
  if (run) return run;
  if (/^\d{9,10}(\.\d+)?$/.test(text)) return sound(+text, true, true);                                                                        // seconds since 1970
  if (/^\d{12,13}$/.test(text)) return sound(+text / 1000, true, true);
  const month = name => MONTHS.indexOf(name.slice(0, 3).toLowerCase()) + 1;
  let date;
  if (m = text.match(/^((?:19|20)\d\d)[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)/)) date = [m[1], m[2], m[3]];
  else if (m = text.match(/^(\d{1,2})[-/. ]([a-z]{3,9})\.?[-/. ,]+((?:19|20)\d\d)(?!\d)/i)) date = [m[3], month(m[2]), m[1]];
  else if (m = text.match(/^([a-z]{3,9})\.? (\d{1,2}),? +((?:19|20)\d\d)(?!\d)/i)) date = [m[3], month(m[1]), m[2]];
  else if (m = text.match(/^(\d{1,2})([-/.])(\d{1,2})\2((?:19|20)\d\d)(?!\d)/)) date = m[2] === "." || day ? [m[4], m[3], m[1]] : [m[4], m[1], m[3]];         // 24.12.2026 has the day first everywhere
  else return null;
  const rest = text.slice(m[0].length).match(/^(?:[T ,]+(\d{1,2}:\d\d[^Z+-]*?))?\s*(Z|UTC|GMT|[-+]\d\d(?::?\d\d)?)?$/i), time = rest?.[1] ? ofDay(rest[1]) : 0, zone = rest?.[2] ?? "";
  if (!rest || time === null) return null;
  const shift = /^[-+]/.test(zone) ? (+zone.slice(1, 3) * 60 + +zone.slice(3).replace(":", "")) * +`${zone[0]}60` : 0;
  return sound(stamp(...date.map(Number)) + time - shift, !!rest[1], !!zone);
}

// Seconds since midnight of 18:30, 18:30:05.2, 6:30 PM or 1830.
function ofDay(text = "") {
  const m = text.match(/^(\d{1,2}):(\d\d)(?::(\d\d)(?:[.,]\d+)?)?\s*(?:([ap])\.?m\.?)?\s*(?:z|utc|gmt)?$/i) ?? text.match(/^([01]\d|2[0-3])([0-5]\d)([0-5]\d)?$/);
  if (!m || +m[1] > (m[4] ? 12 : 24) || +m[2] > 59 || +(m[3] ?? 0) > 60) return null;
  return (m[4] ? +m[1] % 12 + (/p/i.test(m[4]) ? 12 : 0) : +m[1]) * 3600 + +m[2] * 60 + +(m[3] ?? 0);
}

// Is 12/11/2026 the 12th of November? A number above 12 tells. In a short track the number that changes from day to day is the day.
function dayFirst(cells) {
  const dates = cells.map(c => c.match(/^(\d{1,2})([-/])(\d{1,2})\2\d{4}/)).filter(Boolean);
  if (!dates.length) return true;
  const [a, b] = [1, 3].map(k => new Set(dates.map(m => +m[k]))), [bigA, bigB] = [a, b].map(s => [...s].some(v => v > 12));
  if (bigA !== bigB) return bigA;
  if (!bigA && (a.size > 2 && b.size === 1 || b.size > 2 && a.size === 1)) return a.size > 2;
  return stop(`The date "${dates[0].input}" can be read in two ways. Write dates like 2026-12-24.`);
}

// --- whose line is it ------------------------------------------------------------------------

function speaker(names, places) {
  const kinds = i => new Set(places.map(p => p.cells[i] ?? "")).size, plain = w => w.every(x => ["id", "name", "code", "ref"].includes(x));
  const [best] = names.map(words).flatMap((w, i) => w.some(x => NAME.has(x)) && !w.some(x => NO_NAME.has(x) || ODD.has(x)) ? [{ i, w, n: kinds(i) }] : [])
    .filter(c => !(plain(c.w) && places.length > 2 && c.n > places.length * 0.9)).sort((a, b) => b.n - a.n);                  // a number that counts the lines is no name
  return best ? p => p.cells[best.i] || "tracker" : () => "tracker";
}
