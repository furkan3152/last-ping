// The home exam for a file that somebody has made with a program of their own: the same nights, the same rules and the same file to beat as for the networks of
// the button, and as `lastping exam`. Nothing is uploaded, the file runs in this browser.
import { density } from "../area.js";
import { bytes } from "../bytes.js";
import { session } from "../model.js";
import { npz } from "../numpy.js";
import { notes } from "./file.js";
import { sha256 } from "./hash.js";
import { index, unpacked } from "./lessons.js";
import { ahead } from "./team.js";

const HOURS = [24, 48, 72], LARGEST = 3 * 1024 * 1024, FIELDS = 6, MOST = 5, UNANSWERED = 0.01;             // as in src/lastping/config.py
const TRIES = 40;                                                        // questions on which the file is timed
const no = why => { throw new Error(why); };

// `hear(done)` tells how far it is, from 0 to 1. Gives { ahead, fair, practice, until, pace }: the share of sea against our best free file, whether that number means
// anything, what the notes in the file say about it, and how many times as long as our strong formula the file takes.
export async function examine(body, { lessons, record }, hear = () => {}) {
  if (body.byteLength > LARGEST) no("It is larger than 3 MB, and the rules allow no more.");
  const about = await index(lessons), at = `${record}${about.record}`, mine = await ready(body), { practice, learned_until: until } = notes(new Uint8Array(body));
  const [yard, strong] = await Promise.all([unpacked(lessons + about.yard.name), bytes(`${at}index.json`).then(b => JSON.parse(new TextDecoder().decode(b)).line.find(e => e.key === "strong").sha256)]);
  const yardstick = await session({ file: () => bytes(`${at}files/${strong}.onnx`) }, strong), dense = [], night = [];
  let bad = 0, pace = 0;
  for (const [k, date] of about.exam.entries()) {
    const [asked, ...truth] = await Promise.all([npz(`${at}nights/${date}/package.npz`), ...HOURS.map(h => npz(`${at}nights/${date}/truth-${h}.npz`))]), n = asked.code.shape[0];
    if (!k) pace = await time(mine, asked, n) / await time(yardstick, asked, n);
    let seen = performance.now();
    for (let i = 0; i < n; i++) {
      const maps = await answer(mine, asked, n, i);
      if (!maps) bad++;
      HOURS.forEach((_, h) => { const [x, y] = truth[h].xy.values.subarray(i * 2, i * 2 + 2); dense.push(Number.isNaN(x) ? NaN : maps ? density(maps[h], x, y) : 0); });
      night.push(k);
      if (performance.now() - seen > 40) { hear((k + i / n) / about.exam.length); await new Promise(r => setTimeout(r)); seen = performance.now(); }
    }
  }
  if (bad > UNANSWERED * night.length) no(`It gives no valid map for ${bad.toLocaleString("en-US")} of ${night.length.toLocaleString("en-US")} questions. In a map the weights are positive and make 1 together, the sizes are above 0, and everything is finite.`);
  const all = new Float32Array(yard), exam = { night, nights: about.exam.length, yard: all.subarray(all.length - night.length * HOURS.length), bar: about.bar.slice(-about.exam.length) };
  return { ahead: ahead([Float32Array.from(dense)], exam), fair: !until || until <= about.practice_until, practice: Number.isFinite(parseFloat(practice)) ? Number(practice) : null, until, last: about.practice_until, nights: about.exam.length, pace };
}

async function ready(body) {
  try { return await session({ file: async () => body }, await sha256(new Uint8Array(body))); } catch (e) { no(`It does not run here. ${e?.message ?? e}`); }
}

async function run({ ort, model }, asked, n, i) {
  const feed = Object.fromEntries(model.inputNames.map(k => {
    const { values, shape } = asked["in_" + k] ?? no(`It asks for an input called ${k}, and there is none.`), size = values.length / n;
    return [k, new ort.Tensor("float32", values.slice(i * size, (i + 1) * size), [1, ...shape.slice(1)])];
  }));
  return (await model.run(feed)).maps ?? no("Its output has to be called maps.");
}

// The three maps for one question, or nothing when they break a rule.
async function answer(file, asked, n, i) {
  const { data, dims } = await run(file, asked, n, i), k = dims[2];
  if (dims.length !== 4 || dims[0] !== 1 || dims[1] !== HOURS.length || k < 1 || k > MOST || dims[3] !== FIELDS) no(`Its output has the shape ${dims.join(", ")}, and it has to be 1, 3, k, 6 with k up to 5.`);
  const maps = HOURS.map((_, h) => Array.from({ length: k }, (_, j) => data.subarray((h * k + j) * FIELDS, (h * k + j + 1) * FIELDS)));
  return maps.every(map => map.every(m => m.every(Number.isFinite) && m[0] >= 0 && (!m[0] || m[3] > 0 && m[4] > 0)) && Math.abs(map.reduce((s, m) => s + m[0], 0) - 1) <= 1e-3) ? maps : null;
}

async function time(file, asked, n) {
  await run(file, asked, n, 0);                                          // the first one takes longer
  const from = performance.now();
  for (let i = 0; i < TRIES; i++) await run(file, asked, n, i);
  return performance.now() - from;
}
