// The one-button miner: the numbers in its file, the home exam, what it does when, and one whole life of a miner with a made-up chain.
// The values in mine.json come from Python and PyTorch, tests/test_mine.py makes sure that they still do.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";
import { density } from "../js/area.js";
import { bytes } from "../js/bytes.js";
import { npz } from "../js/numpy.js";
import { bits, half, number } from "../js/mine/half.js";
import { notes, write } from "../js/mine/file.js";
import { BETTER, DOOR, PAUSE, STEP, decided, firstNight, openMiner, wish } from "../js/mine/miner.js";
import { proof } from "../js/mine/proof.js";
import { openStore } from "../js/mine/store.js";
import { ahead, choose, densities, marks } from "../js/mine/team.js";
import { next } from "../js/mine/plan.js";
import { WORDS, complaint } from "../js/mine/words.js";
import { way } from "../js/mine/way.js";

const right = JSON.parse(readFileSync(new URL("./mine.json", import.meta.url)));
const near = (a, b, digits, what) => assert.ok(Number.isNaN(a) && Number.isNaN(b) || Math.abs(a - b) <= digits, `${what}: ${a} is not ${b}`);
const place = process.env.RECORD ?? "https://furkan3152.github.io/last-ping-record/", record = (/^https?:/.test(place) ? place : pathToFileURL(place).href).replace(/\/*$/, "/");
const HOUR = 36e5, DAY = 24 * HOUR, NOON = Date.parse("2026-12-26T12:00:00Z");

test("numbers in 16 bits are the ones of numpy", () => {
  right.half.forEach(([x, code]) => assert.equal(bits(x), code, `${x}`));
  for (let h = 0; h < 65536; h++) if ((h & 0x7c00) !== 0x7c00) assert.equal(bits(number(h)), h, `${h}`);
  assert.deepEqual([...half(new Float32Array([0.1, -3]))].map(v => bits(v)), [bits(0.1), bits(-3)]);
});

test("a step of the training program is the step of PyTorch", async () => {
  const { layers: [n, a, b], batch, x, unit, y, days, start, rate, decay, losses, end } = right.steps;
  for (const file of ["learn.wasm", "learn-relaxed.wasm"]) {
    const module = await WebAssembly.compile(readFileSync(new URL(`../js/mine/${file}`, import.meta.url))).catch(() => null);
    if (!module) { assert.notEqual(file, "learn.wasm"); continue; }                    // an old Node does not know the faster instructions
    const c = (await WebAssembly.instantiate(module, {})).exports, at = [x.length, y.length * 4, days.length * 4, batch * 4].map(size => c.take(size));
    assert.ok(c.net(n, a, b, batch, 1));
    new Int8Array(c.memory.buffer, at[0], x.length).set(x);
    new Float32Array(c.memory.buffer, at[1], y.length).set(y.map(v => v ?? NaN));
    new Float32Array(c.memory.buffer, at[2], days.length).set(days);
    new Int32Array(c.memory.buffer, at[3], batch).set(Array.from({ length: batch }, (_, i) => i));
    new Float32Array(c.memory.buffer, c.weights(), c.size()).set(start);
    losses.forEach((right, k) => near(c.step(at[0], 1, unit, at[1], at[2], 0, at[3], rate, decay, 0), right, 2e-4, `${file}, loss ${k}`));
    const w = new Float32Array(c.memory.buffer, c.weights(), c.size());
    end.forEach((right, i) => near(w[i], right, 1e-3, `${file}, weight ${i}`));
  }
});

test("a file holds the weights at their places, and notes that can be read again", () => {
  const sizes = [["weights.0", 6], ["bias.0", 2], ["weights.1", 2], ["bias.1", 1], ["weights.2", 12], ["bias.2", 12]], members = 2, empty = new Uint8Array([8, 10, 18, 72, ...new Uint8Array(72 * members / 2)]);
  let at = 4;
  const places = sizes.map(([name, size]) => { const place = { name, at, shape: [members, size] }; at += size * members * 2; return place; }), weights = [1, 2].map(m => Float32Array.from({ length: 35 }, (_, i) => m * i / 4));
  const room = new Uint8Array(at).map((_, i) => empty[i] ?? 0);
  room[3] = 0;                                                                       // a field without anything, and the weights are not looked at
  const file = write(room, { layers: [2, 1], members, places }, 3, weights, { practice: "-0.1729", lessons: "ağ" }), view = new DataView(file.buffer);
  assert.deepEqual([0, 5, 6, 11].map(i => number(view.getUint16(4 + 2 * i, true))), [0, 1.25, 0, 2.5]);             // both networks one after the other, matrix by matrix
  assert.equal(number(view.getUint16(at - 2, true)), 17);
  assert.throws(() => write(room, { layers: [2, 1], members, places }, 4, weights), /wrong size/);
  assert.deepEqual(notes(file.subarray(at)), { practice: "-0.1729", lessons: "ağ" });
  assert.deepEqual(notes(new Uint8Array([8, 10, 58, 1, 0])), {});
});

test("the home exam gives the marks of the validator", () => {
  const { answers, y, days, night, nights, yard, bar, marks: all, ahead: ratio } = right.exam;
  const team = answers.map(a => densities(Float32Array.from(a), Float32Array.from(y, v => v ?? NaN), Float32Array.from(days))), exam = { night, nights, yard: yard.map(v => v ?? NaN), bar };
  marks(team, exam).forEach((v, k) => near(v, all[k], 1e-5, `night ${k}`));
  near(ahead(team, exam), ratio, 1e-5, "ahead");
  marks([team[0]], exam).forEach((v, k) => near(v, right.exam.alone[k], 1e-5, `alone, night ${k}`));
});

test("the best team is found, and nobody is in it twice", () => {
  const exam = { night: Array.from({ length: 40 }, (_, i) => i % 4), nights: 4, yard: Float32Array.from({ length: 120 }, () => 9), bar: [9, 9, 9, 9] };
  const good = i => Float32Array.from({ length: 120 }, (_, q) => q % 6 === i ? 0.01 : 1e-5), poor = () => new Float32Array(120).fill(1e-5);
  const pool = [poor(), good(0), poor(), good(1), good(2), poor(), good(3), good(4)], { team, ahead: value } = choose(pool, exam, 5);
  assert.deepEqual(team.toSorted(), [1, 3, 4, 6, 7]);
  near(value, ahead([1, 3, 4, 6, 7].map(i => pool[i]), exam), 1e-12, "value");
  assert.deepEqual(choose(pool.slice(0, 2), exam, 5).team.toSorted(), [0, 1]);
});

test("before a file is handed in, the program of the validators answers with it, and has to say what the training program said", async () => {
  const at = `${record}rehearsal/`, night = "2026-12-20", key = "past-winds-1", { line } = JSON.parse(new TextDecoder().decode(await bytes(`${at}index.json`)));
  const [body, { maps }, ...truth] = await Promise.all([bytes(`${at}files/${line.find(e => e.key === key).sha256}.onnx`), npz(`${at}nights/${night}/maps/${key}.npz`), ...[24, 48, 72].map(h => npz(`${at}nights/${night}/truth-${h}.npz`))]);
  const k = maps.shape[2], map = (q, h) => Array.from({ length: k }, (_, j) => maps.values.subarray(((q * 3 + h) * k + j) * 6, ((q * 3 + h) * k + j + 1) * 6));
  const dense = Float32Array.from({ length: 120 }, (_, i) => density(map(Math.floor(i / 3), i % 3), ...truth[i % 3].xy.values.subarray(2 * Math.floor(i / 3), 2 * Math.floor(i / 3) + 2)));       // what Python had answered that night
  const good = await proof(body, { night, dense }, record);
  assert.ok(good.apart < 0.002 && good.count > 110, JSON.stringify(good));
  await assert.rejects(proof(body, { night, dense: dense.toReversed() }, record), /does not answer as/);
  await assert.rejects(proof(new ArrayBuffer(3 * 1024 * 1024 + 1), { night, dense }, record), /larger than/);
});

test("first five networks practise, then the same five learn from all nights, then the search goes on", () => {
  const nets = [], add = (more = {}) => { const n = { ...next(nets, nets.length + 1, more.team, undefined, () => 0.4) }; nets.push(n); return n; };
  for (let i = 0; i < 5; i++) assert.equal(add().set, "practice");
  nets.forEach((n, i) => { n.mark = -0.1 - i / 100; });
  const finals = Array.from({ length: 5 }, () => add());
  assert.deepEqual(finals.map(n => [n.set, n.of]), [1, 2, 3, 4, 5].map(i => ["all", i]));
  assert.ok(finals.every((n, i) => n.recipe === nets[i].recipe && n.looks === nets[i].looks));
  const other = add();
  assert.equal(other.set, "practice");
  assert.equal(Object.keys(other.recipe).filter(k => k !== "layers" && other.recipe[k] !== nets[0].recipe[k]).length, 1);
  other.mark = -0.3;
  assert.deepEqual([add({ team: [...nets.slice(0, 4), other] })].map(n => [n.set, n.of]), [["all", other.id]]);
});

test("the time that is left is measured from the first step of the networks, not from the moment the button was pressed", () => {
  const at = (s, done) => way({ nets: [], work: done.map(d => d === null ? null : { set: "practice", done: d }) }, NOON + s * 1000).minutes;
  for (let s = 0; s <= 40; s += 5) assert.equal(at(s, []), null);                                   // the lessons come in
  assert.equal(at(41, [0, 0]), null);
  for (let s = 42; s < 60; s += 3) assert.equal(at(s, [(s - 41) / 300, (s - 41) / 300]), null, `${s}`);        // too early to say
  const left = at(75, [34 / 300, 34 / 300]);                                                        // two networks at a time, 300 seconds each, ten in all
  near(left, (1500 - 34) / 60, 0.5, "minutes");
  near(at(200, [159 / 300, 159 / 300]), (1500 - 159) / 60, 0.5, "minutes");
});

test("when a file goes into the race", () => {
  const file = { sha: "b", ahead: -0.15 }, last = (more = {}) => ({ sha: "a", ahead: -0.14, at: NOON - 2 * HOUR, ...more });
  assert.equal(wish(null, null, NOON).do, "learn");
  assert.equal(wish({ ...file, ahead: -DOOR + 0.001 }, null, NOON).do, "learn");
  assert.equal(wish(file, null, NOON).do, "lock");
  assert.equal(wish(file, last(), NOON).do, "lock");                                                  // still the same day, nobody has fetched the old one
  assert.equal(wish(file, last({ sha: "b" }), NOON).do, "race");
  assert.equal(wish(file, last({ ahead: -0.15 + BETTER / 2 }), NOON).do, "race");
  assert.equal(wish(file, last({ ahead: -0.2 }), NOON).do, "race");
  assert.deepEqual(wish(null, last(), NOON), { do: "race", fixed: false });                               // a second computer has handed in a file, this one has none yet
  assert.deepEqual(wish(file, last({ at: NOON - DAY }), NOON), { do: "race", fixed: true });               // from the next day on, a little better is not enough
  const step = last({ ahead: file.ahead + STEP });
  assert.deepEqual(wish(file, { ...step, at: NOON - DAY }, NOON), { do: "wait", until: NOON - DAY + PAUSE });
  assert.equal(wish(file, { ...step, at: NOON - PAUSE }, NOON).do, "lock");
  assert.deepEqual(wish(file, null, NOON + 11.8 * HOUR), { do: "wait", until: NOON + 12 * HOUR });        // the file would not be in the box in time
  assert.equal(new Date(firstNight(NOON)).toISOString(), "2026-12-27T00:00:00.000Z");
  assert.equal(new Date(decided(NOON)).toISOString(), "2027-01-03T06:00:00.000Z");
});

test("the page and the console say the same in both languages", () => {
  const shape = v => typeof v === "function" ? `f${v.length}` : Array.isArray(v) ? v.map(shape) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, shape(x)])) : typeof v;
  assert.deepEqual(shape(WORDS.tr), shape(WORDS.en));
  for (const [name, w] of Object.entries(WORDS)) for (const where of ["engine", "chain", "box", "closed", "other"]) assert.ok(complaint(w, { where, text: "why" }).length > 15, `${name} ${where}`);
  assert.match(WORDS.tr.learnDone(-0.164, true), /%16,4 daha az deniz/);
  assert.match(WORDS.en.learnDone(-0.164, false), /16\.4% less sea/);
});

// An engine that trains nothing. It says at once what the real one says after some minutes, and what it is told to say.
const engine = new URL(`data:text/javascript,${encodeURIComponent(`
  import { readFileSync } from "node:fs";
  import { parentPort } from "node:worker_threads";
  let lessons;
  const file = (ahead, letter) => { const body = new TextEncoder().encode(letter).buffer; parentPort.postMessage({ file: { body, ahead, lessons, nets: letter, last: { night: "2026-12-20", dense: new Float32Array(3) } } }); };
  parentPort.on("message", what => {
    if ("rest" in what) parentPort.postMessage({ work: [what.rest] });
    if (what.start) { lessons = JSON.parse(readFileSync(new URL("index.json", what.start.lessons))).id; parentPort.postMessage({ open: { rows: 1, nights: 1, nets: what.start.saved.length, lessons } }); parentPort.postMessage({ net: { id: 1, set: "practice", mark: -0.14, recipe: { rate: 1 }, weights: new Float32Array([1, 2.5]) } }); }
    if (what.threads === 1) file(-0.16, "a");
    if (what.threads === 2) file(-0.17, "b");
    if (what.threads === 3) file(-0.25, "c");
    if (what.threads === 4) file(-0.3, "d");
  });`)}`);

test("the whole life of a miner", async t => {
  const folder = mkdtempSync(join(tmpdir(), "mine-")), store = await openStore(join(folder, "miner")), calls = [], lessons = id => writeFileSync(join(folder, "index.json"), JSON.stringify({ id }));
  lessons("old");
  let time = NOON, free = 0, uid = null, lock = null, shut = false, closed = false, cut = false, view;
  const chain = {
    look: async () => ({ free, price: 0.0005, uid, lock, block: 100 }), needs: async () => ({ register: 0.0016, lock: 0.0144 }),
    register: async ({ wallet }) => { calls.push(`register ${wallet.hotkey}`); uid = 7; return { ok: true, block: 101 }; },
    lock: async ({ text }) => { calls.push(`lock ${text}`); lock = { text, at: time, block: 102 }; return cut ? new Promise(() => {}) : { ok: true, block: 102 }; },
  };
  const box = {
    cleanName: t => t.toLowerCase().replace(/[^a-z0-9-]/g, ""), address: ({ name, seal }) => `https://box.test/f/${name}/${seal.slice(0, 16)}.onnx`,
    reach: async () => { if (closed) throw Object.assign(new Error("no way"), { where: "closed" }); return "door.test"; },
    put: async ({ door, name, hotkey, body }) => { assert.equal(door, "door.test"); if (shut) throw new Error("503"); calls.push(`put ${name} ${hotkey} ${new TextDecoder().decode(body)}`); },
  };
  const wallet = { newWallet: async () => ({ secret: "s1", coldkey: "5C", hotkey: "5Habcde", words: {} }), openWallet: async secret => ({ secret, coldkey: "5C", hotkey: "5Habcde", words: {} }) };
  const settings = { network: "test", netuid: 775, lessons: pathToFileURL(folder) + "/", cores: 4, threads: 3 }, open = () => openMiner({ store, settings, chain, box, wallet, engine, test: async body => { if (!body.byteLength) throw new Error("empty"); }, hear: v => { view = v; }, now: () => time, every: 1e9 });
  const until = async what => { for (let i = 0; i < 400; i++) { if (what()) return; await new Promise(r => setTimeout(r, 10)); } assert.fail(`${what}, ${JSON.stringify(view)}`); };

  let miner = await open();
  t.after(() => miner.close());
  assert.equal(miner.wasOn, false);
  assert.equal(miner.view.coldkey, undefined);                                      // nothing is made before the button is pressed
  await miner.start();
  await until(() => view.nets.length === 1 && view.step === "coins");
  assert.deepEqual([view.on, view.coldkey, view.name, calls.length], [true, "5C", "miner-abcde", 0]);
  assert.ok(await miner.rename("Deniz Feneri!"));
  await miner.threads(1);
  await until(() => view.file?.ahead === -0.16);
  await miner.tend();
  assert.deepEqual([view.step, calls.length], ["coins", 0]);
  free = 0.0159;                                                                     // enough for the place, not for the lock after it
  await miner.tend();
  assert.deepEqual([view.step, view.coins, calls.length], ["coins", 0.0159, 0]);
  free = 2;
  closed = true;                                                                     // a provider that closes the box: a place in the subnet, but no lock on a file that nobody could fetch
  await miner.tend();
  assert.deepEqual([calls.length, view.trouble.where, view.uid], [1, "closed", 7]);
  closed = false;
  await miner.tend();
  assert.equal(calls.length, 3, calls.join());
  assert.equal(calls[0], "register 5Habcde");
  assert.match(calls[1], /^lock lastping1:[0-9a-f]{64}:https:\/\/box\.test\/f\/denizfeneri\/[0-9a-f]{16}\.onnx$/);
  assert.equal(calls[2], "put denizfeneri 5Habcde a");
  assert.deepEqual([view.step, view.locks.length, view.locks[0].sent, view.trouble], ["race", 1, true, null]);

  shut = true;                                                                       // a better file on the same day, but the box does not answer
  await miner.threads(2);
  await until(() => view.trouble?.where === "box");
  assert.deepEqual([calls.length, view.locks.at(-1).sent], [4, false]);
  await miner.stop();
  miner.close();

  shut = false;                                                                      // another visit, on which the file goes where it belongs
  miner = await open();
  assert.deepEqual([miner.view.on, miner.view.name, miner.view.file.ahead, miner.view.locks.length, miner.view.nets.length], [false, "denizfeneri", -0.17, 2, 1]);
  await miner.tend();
  assert.deepEqual([calls.at(-1), view.locks.at(-1).sent, view.trouble], ["put denizfeneri 5Habcde b", true, null]);

  const theirs = notes => `lastping1:x:data:application/octet-stream;base64,${Buffer.from(write(new Uint8Array(), { layers: [], members: 0, places: [] }, 0, [], notes)).toString("base64")}`;
  lock = { text: theirs({ practice: "-0.2000", lessons: "old" }), at: time, block: 200 };            // a second computer of the same miner had a better one
  await miner.tend();
  assert.deepEqual([view.step, view.last.ahead, view.trouble, calls.length], ["race", -0.2, null, 5]);
  lock = { text: theirs({ producer: "somebody" }), at: time, block: 201 };                           // a file from another program: hands off
  await miner.tend();
  assert.equal(view.trouble.where, "other");
  assert.equal(calls.length, 5);

  lock = { text: view.locks.at(-1).text, at: time, block: 202 };                                     // the next day this file is fixed, and the computer rests until somebody wants more
  await miner.start();
  await until(() => view.open);
  await miner.tend();
  assert.deepEqual([view.on, view.rest], [true, false]);
  assert.equal((await open()).wasOn, true);
  time += DAY;
  await miner.tend();
  await until(() => view.work[0] === true);
  assert.deepEqual([view.step, view.on, view.rest], ["race", false, true]);
  await miner.start();
  await miner.tend();
  assert.deepEqual([view.on, view.rest, calls.length], [true, false, 5]);

  await miner.stop();                                                                // it rests again after another visit, and wakes up as soon as there are new lessons
  miner.close();
  miner = await open();
  await miner.start();
  await until(() => view.open);
  await miner.tend();
  assert.deepEqual([view.on, view.rest], [false, true]);
  lessons("new");
  await miner.tend();
  assert.equal(view.on, false);                                                      // asked a moment ago
  time += HOUR;
  await miner.tend();
  await until(() => view.open?.lessons === "new");
  await miner.tend();
  assert.deepEqual([view.on, view.rest, view.trouble, calls.length], [true, false, null, 5]);

  time += PAUSE;                                                                     // the page is closed just when the chain has taken the next lock
  cut = true;
  await miner.threads(3);
  await until(() => calls.length === 6 && view.busy === "lock");
  miner.close();
  cut = false;
  miner = await open();
  await miner.tend();
  assert.deepEqual([calls.length, calls.at(-1), view.locks.length, view.locks.at(-1).sent, view.locks.at(-1).ahead, view.trouble], [7, "put denizfeneri 5Habcde c", 3, true, -0.25, null]);

  const empty = createServer((_, r) => r.writeHead(404).end()).listen(0, "127.0.0.1");               // another computer of the same miner wrote a lock, and its file never came
  t.after(() => empty.close());
  await new Promise(r => empty.once("listening", r));
  time += PAUSE;
  lock = { text: `lastping1:y:http://127.0.0.1:${empty.address().port}/f/x.onnx`, at: time, block: 300 };
  await miner.start();
  await miner.threads(4);
  await until(() => view.file.ahead === -0.3 && view.trouble?.where === "box");
  assert.equal(calls.length, 7);                                                     // it may still be on its way
  time += 2 * HOUR;
  await miner.tend();
  assert.deepEqual([calls.length, calls.at(-1), view.trouble], [9, "put denizfeneri 5Habcde d", null]);
  miner.close();
  await new Promise(r => setTimeout(r, 100));                                        // what it was writing down
  rmSync(folder, { recursive: true });
});
