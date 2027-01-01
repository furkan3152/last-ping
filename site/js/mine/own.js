// The home exam for a file that somebody has made with a program of their own: the same nights, the same rules and the same file to beat as for the networks of
// the button, and as `lastping exam`. A file that has learned from these nights is asked about the newest nights of the live race instead. Nothing is uploaded, the file runs in this browser.
import { density } from "../area.js";
import { bytes } from "../bytes.js";
import { session } from "../model.js";
import { npz } from "../numpy.js";
import { notes } from "./file.js";
import { sha256 } from "./hash.js";
import { again, index, unpacked } from "./lessons.js";
import { odd } from "./plain.js";
import { ahead, loss } from "./team.js";

const HOURS = [24, 48, 72], LARGEST = 3 * 1024 * 1024, NOTES = 200, FIELDS = 6, MOST = 5, FEW = 5, NEWEST = 14, UNANSWERED = 0.01, FARTHEST = 20000;             // as in src/lastping/config.py
// NOTES leaves room for the two notes that work.js adds
const TRIES = 40;                                                        // questions on which the file is timed
const no = why => { throw Object.assign(new Error(why), { wrong: true }); };             // the file is wrong, and not the connection

// `hear(done)` tells how far it is, from 0 to 1. Gives { ahead, fair, live, practice, until, pace }: the share of sea against our best free file, whether that number
// means anything, whether it comes from the live race, what the notes in the file say about it, and how many times as long as our strong formula the file takes.
export async function examine(body, { lessons, record }, hear = () => {}) {
  if (body.byteLength > LARGEST - NOTES) no("It is larger than 3 MB, and the rules allow no more.");
  const strange = odd(body);
  if (strange) no(strange);
  const about = await index(lessons), at = `${record}${about.record}`, { practice, learned_until: until } = notes(new Uint8Array(body)), claim = practice?.trim() ? Number(practice) : null;
  if (claim !== null && !(Math.abs(claim) < 1)) no(`Its note “practice” says ${practice}. It has to be a plain number, such as -0.271 for 27.1% less sea.`);
  const seen = until && until > about.practice_until, [practised, now] = await Promise.all([at, seen && record].map(from => from && again(() => bytes(`${from}index.json`)).then(b => JSON.parse(new TextDecoder().decode(b)))));
  const newest = seen ? fresh(now, until, about.nights.at(-1)) : [], live = newest.length >= FEW, nights = live ? newest : about.exam, home = live ? record : at;          // fewer nights than a race needs say too little
  const strong = practised.line.find(e => e.key === "strong").sha256, yard = live ? [] : new Float32Array(await unpacked(lessons + about.yard.name));
  const yardstick = await session({ file: () => again(() => bytes(`${at}files/${strong}.onnx`)) }, strong), mine = await ready(body), dense = [], night = [];
  let pace = 0;
  for (const [k, date] of nights.entries()) {
    const [asked, ...truth] = await Promise.all(["package", ...HOURS.map(h => `truth-${h}`)].map(name => again(() => npz(`${home}nights/${date}/${name}.npz`)))), n = asked.code.shape[0];
    const ours = live && (await again(() => npz(`${home}nights/${date}/maps/strong.npz`))).maps;
    if (!k) pace = await time(mine, asked, n) / await time(yardstick, asked, n);
    let rest = performance.now(), bad = 0;
    for (let i = 0; i < n; i++) {
      const maps = await answer(mine, asked, n, i);
      HOURS.forEach((_, h) => { if (!maps[h]) bad++; const [x, y] = truth[h].xy.values.subarray(i * 2, i * 2 + 2); dense.push(Number.isNaN(x) ? NaN : maps[h] ? density(maps[h], x, y) : 0); if (ours) yard.push(loss(density(stored(ours, i, h), x, y), h)); });
      night.push(k);
      if (performance.now() - rest > 40) { hear((k + i / n) / nights.length); await new Promise(r => setTimeout(r)); rest = performance.now(); }
    }
    if (bad > UNANSWERED * n * HOURS.length) no(`In the night of ${date} it gives no valid map for ${bad.toLocaleString("en-US")} of ${(n * HOURS.length).toLocaleString("en-US")} answers. In a map the weights are positive and make 1 together, the sizes are above 0, and everything is finite.`);
  }
  const exam = { night, nights: nights.length, yard: yard.slice(-night.length * HOURS.length), bar: live ? nights.map(n => now.scores[n][now.best][0]) : about.bar.slice(-nights.length) };
  return { ahead: ahead([Float32Array.from(dense)], exam), fair: !seen, live, practice: claim, until, last: about.practice_until, nights: nights.length, pace };
}

// The newest finished nights of the live race of which the file cannot know how they ended: an answer comes three days after its night. Everybody has the nights
// that we publish, our free files too, so those may be known up to the last one, as in `lastping exam`.
export function fresh({ scores, best }, until, published) {
  const days = n => (Date.parse(n) - Date.parse(until)) / 864e5;
  return Object.keys(scores).filter(n => scores[n][best] && days(n) >= (until <= published ? 1 : HOURS.length + 1)).sort().slice(-NEWEST);
}

const stored = ({ values, shape: [, , k] }, i, h) => Array.from({ length: k }, (_, j) => values.subarray(((i * HOURS.length + h) * k + j) * FIELDS, ((i * HOURS.length + h) * k + j + 1) * FIELDS));

async function ready(body) {
  try { return await session({ file: async () => body }, await sha256(new Uint8Array(body))); } catch (e) { no(`It does not run here. ${e?.message ?? e}`); }
}

async function run({ ort, model }, asked, n, i) {
  const feed = Object.fromEntries(model.inputNames.map(k => {
    const { values, shape } = asked["in_" + k] ?? no(`It asks for an input called ${k}, and there is none.`), size = values.length / n;
    return [k, new ort.Tensor("float32", values.slice(i * size, (i + 1) * size), [1, ...shape.slice(1)])];
  }));
  const out = await model.run(feed).catch(e => no(`It breaks while it answers. ${e?.message ?? e}`));
  return out.maps ?? no("Its output has to be called maps.");
}

// The three maps for one question, and nothing in the place of one that breaks a rule.
async function answer(file, asked, n, i) {
  const { data, dims } = await run(file, asked, n, i), k = dims[2];
  if (dims.length !== 4 || dims[0] !== 1 || dims[1] !== HOURS.length || k < 1 || k > MOST || dims[3] !== FIELDS) no(`Its output has the shape ${dims.join(", ")}, and it has to be 1, 3, k, 6 with k up to 5.`);
  const maps = HOURS.map((_, h) => Array.from({ length: k }, (_, j) => data.subarray((h * k + j) * FIELDS, (h * k + j + 1) * FIELDS)));
  const fine = m => m.every(Number.isFinite) && m[0] >= 0 && (!m[0] || m[3] > 0 && m[4] > 0 && m.subarray(1, 5).every(v => Math.abs(v) <= FARTHEST));
  return maps.map(map => map.every(fine) && Math.abs(map.reduce((s, m) => s + m[0], 0) - 1) <= 1e-3 ? map : null);
}

async function time(file, asked, n) {
  await run(file, asked, n, 0);                                          // the first one takes longer
  const from = performance.now();
  for (let i = 0; i < TRIES; i++) await run(file, asked, n, i);
  return performance.now() - from;
}
