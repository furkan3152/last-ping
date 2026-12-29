// The lessons: past nights as the numbers that a network looks at, and where the buoys really were. Made by tools/lessons.py.
import { bytes } from "../bytes.js";
import { sha256 } from "./hash.js";

export const BATCH = 512, PARCEL = 16 * BATCH, OUT = 15;                  // rows in one step, rows in one parcel, numbers in one answer

const zipped = body => { const [a, b] = new Uint8Array(body, 0, Math.min(2, body.byteLength)); return a === 0x1f && b === 0x8b; };
const unzip = async body => zipped(body) ? new Response(new Blob([body]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer() : body;      // some servers unpack it themselves

// Everything in one place: x [rows, columns] in small whole numbers, the rest as it is. `hear(done, all)` counts the bytes. `older` are the nights that
// only some ways of learning use. They stand before the others, and the questions of the exam stay the same.
export async function open(base, hear = () => {}, older = false) {
  const about = await index(base);
  const extra = older && about.older ? about.older.reduce((s, p) => s + p.rows, 0) : 0;
  if (extra) Object.assign(about, { parts: [...about.older, ...about.parts], nights: [...about.older.flatMap(p => between(...p.nights)), ...about.nights].sort() });
  const n = about.columns, rows = about.parts.reduce((s, p) => s + p.rows, 0), all = about.parts.reduce((s, p) => s + p.bytes, 0);
  const out = { about, columns: n, rows, extra, unit: about.unit, x: new Int8Array(rows * n), y: new Float32Array(rows * 6), days: new Float32Array(rows * 3), night: new Uint16Array(rows) };
  const from = about.parts.map((_, i) => about.parts.slice(0, i).reduce((s, p) => s + p.rows, 0));
  const when = new Map(about.nights.map((n, i) => [day(n), i]));
  let done = 0, next = 0;
  const line = async () => {
    while (next < about.parts.length) {
      const i = next++, p = about.parts[i];
      const body = await unzip(await fetchPart(base + p.name));
      if (body.byteLength !== p.rows * (n + 30)) throw new Error("A part of the lessons arrived damaged.");
      fill(out, from[i], p.rows, body, k => when.get(day(p.nights[0]) + k));
      hear(done += p.bytes, all);
    }
  };
  const [straight] = await Promise.all([fetchPart(base + about.line.name).then(unzip), line(), line(), line()]);
  return { ...out, line: new Float32Array(straight), ...questions(out, new Float32Array(await unzip(await fetchPart(base + about.yard.name)))), file: async () => new Uint8Array(await unzip(await fetchPart(base + about.file.name))) };
}

const day = date => Date.parse(date) / 864e5;
const between = (first, last) => Array.from({ length: day(last) - day(first) + 1 }, (_, i) => new Date((day(first) + i) * 864e5).toISOString().slice(0, 10));

// The nights that no network of the practice has seen: on the earlier ones a miner chooses its team, on the later ones the team is examined.
function questions({ about, rows, night }, yard) {
  const place = new Map([...about.choice, ...about.exam].map((n, i) => [about.nights.indexOf(n), i])), list = [];
  for (let r = 0; r < rows; r++) if (place.has(night[r])) list.push(r);
  list.sort((a, b) => place.get(night[a]) - place.get(night[b]) || a - b);
  const k = about.choice.length, edge = list.filter(r => place.get(night[r]) < k).length;
  const part = (from, to, first, count) => ({ from: from * 3, to: to * 3, nights: count, night: list.slice(from, to).map(r => place.get(night[r]) - first),
    yard: yard.subarray(from * 3, to * 3), bar: about.bar.slice(first, first + count) });
  return { questions: Int32Array.from(list), choice: part(0, edge, 0, k), exam: part(edge, list.length, k, about.exam.length) };
}

// How the questions of the last exam night were turned, for a chart: three numbers for each. Small, so a page can ask for it on its own.
export async function turns(base) {
  const about = await index(base);
  return { about, turn: new Float32Array(await unzip(await fetchPart(base + about.turn.name))) };
}

export const index = async base => JSON.parse(new TextDecoder().decode(await again(() => bytes(`${base}index.json?${Math.floor(Date.now() / 36e5)}`))));      // a new one is seen within the hour

export const unpacked = async url => unzip(await fetchPart(url));

// A part that has been here before is not downloaded again. Its name ends with the first letters of its checksum, so a damaged one is noticed and fetched once more.
async function fetchPart(url) {
  const sum = url.match(/-([0-9a-f]{8})\.gz$/)?.[1], whole = async body => zipped(body) && (!sum || (await sha256(new Uint8Array(body))).startsWith(sum));
  const shelf = globalThis.caches ? await caches.open("last-ping-lessons").catch(() => null) : null, there = await (await shelf?.match(url))?.arrayBuffer();
  if (there && await whole(there)) return there;
  return again(async () => {
    const body = await bytes(url);
    if (await whole(body)) await shelf?.put(url, new Response(body.slice(0))).catch(() => {});
    else if (zipped(body)) throw new Error("A part of the lessons arrived damaged.");
    return body;
  });
}

// Tries a download once more when it fails, after one, two and three seconds.
export async function again(what, times = 4) {
  for (let k = 1; ; k++) try { return await what(); } catch (e) { if (k === times) throw e; await new Promise(r => setTimeout(r, 1000 * k)); }
}

// In a part every column stands in one piece, because that packs better.
function fill({ columns: n, x, y, days, night }, at, rows, buffer, place) {
  const codes = new Int8Array(buffer, 0, rows * n);
  for (let c = 0; c < n; c++) for (let r = 0, from = c * rows, to = at * n + c; r < rows; r++, to += n) x[to] = codes[from + r];
  let k = rows * n;
  y.set(new Float32Array(buffer.slice(k, k += rows * 24)), at * 6);
  const age = new Float32Array(buffer.slice(k, k += rows * 4));
  for (let r = 0; r < rows; r++) for (let h = 0; h < 3; h++) days[(at + r) * 3 + h] = (24 * (h + 1) + age[r]) / 24;
  night.set(new Uint16Array(buffer.slice(k, k + rows * 2)).map(place), at);
}
