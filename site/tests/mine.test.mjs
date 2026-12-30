// The one-button miner: the numbers in its file, the home exam, what it does when, what it says, and the lives of some miners with a made-up chain.
// The values in mine.json come from Python and PyTorch, tests/test_mine.py makes sure that they still do.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { gzipSync } from "node:zlib";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";
import { density } from "../js/area.js";
import { bytes } from "../js/bytes.js";
import { npz } from "../js/numpy.js";
import { bits, half, number } from "../js/mine/half.js";
import { notes, write } from "../js/mine/file.js";
import { open as lessons, turns } from "../js/mine/lessons.js";
import { DOOR, PAUSE, STEP, openMiner, wish } from "../js/mine/work.js";
import { DAY, HOUR, deadline, decided, firstNight } from "../js/mine/nights.js";
import { proof } from "../js/mine/proof.js";
import { fate, steps } from "../js/mine/steps.js";
import { openStore } from "../js/mine/store.js";
import { ahead, choose, densities, marks } from "../js/mine/team.js";
import { WAYS, known, next } from "../js/mine/plan.js";
import { complaint, words } from "../js/mine/words.js";
import { way } from "../js/mine/way.js";

const right = JSON.parse(readFileSync(new URL("./mine.json", import.meta.url)));
const near = (a, b, digits, what) => assert.ok(Number.isNaN(a) && Number.isNaN(b) || Math.abs(a - b) <= digits, `${what}: ${a} is not ${b}`);
const place = process.env.RECORD ?? "https://furkan3152.github.io/last-ping-record/", record = (/^https?:/.test(place) ? place : pathToFileURL(place).href).replace(/\/*$/, "/");
const MINUTE = 6e4, NOON = Date.parse("2026-12-26T12:00:00Z");

test("numbers in 16 bits are the ones of numpy", () => {
  right.half.forEach(([x, code]) => assert.equal(bits(x), code, `${x}`));
  for (let h = 0; h < 65536; h++) if ((h & 0x7c00) !== 0x7c00) assert.equal(bits(number(h)), h, `${h}`);
  assert.deepEqual([...half(new Float32Array([0.1, -3]))].map(v => bits(v)), [bits(0.1), bits(-3)]);
});

test("a step of the training program is the step of PyTorch", async () => {
  const { layers: [n, a, b], pairs, batch, x, unit, y, days, start, rate, decay, losses, end } = right.steps;
  for (const file of ["learn.wasm", "learn-relaxed.wasm"]) {
    const module = await WebAssembly.compile(readFileSync(new URL(`../js/mine/${file}`, import.meta.url))).catch(() => null);
    if (!module) { assert.notEqual(file, "learn.wasm"); continue; }                    // an old Node does not know the faster instructions
    const c = (await WebAssembly.instantiate(module, {})).exports, at = [x.length, y.length * 4, days.length * 4, batch * 4].map(size => c.take(size));
    assert.ok(c.net(n, a, b, pairs, batch, 1));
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
  const sizes = [["weights.0", 6], ["bias.0", 2], ["weights.1", 2], ["bias.1", 1], ["weights.2", 15], ["bias.2", 15]], members = 2, empty = new Uint8Array([8, 10, 18, 72, ...new Uint8Array(82 * members / 2)]);
  let at = 4;
  const places = sizes.map(([name, size]) => { const place = { name, at, shape: [members, size] }; at += size * members * 2; return place; }), weights = [1, 2].map(m => Float32Array.from({ length: 41 }, (_, i) => m * i / 4));
  const room = new Uint8Array(at).map((_, i) => empty[i] ?? 0);
  room[3] = 0;                                                                       // a field without anything, and the weights are not looked at
  const file = write(room, { layers: [2, 1], members, places }, 3, weights, { practice: "-0.1729", lessons: "ağ" }), view = new DataView(file.buffer);
  assert.deepEqual([0, 5, 6, 11].map(i => number(view.getUint16(4 + 2 * i, true))), [0, 1.25, 0, 2.5]);             // both networks one after the other, matrix by matrix
  assert.equal(number(view.getUint16(at - 2, true)), 20);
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

test("a new way of learning first shows what it can do, and its networks join the ones that are there", () => {
  const net = (id, more) => ({ id, set: "practice", mark: -0.1, recipe: { looks: 1 }, ...more }), old = [1, 2, 3, 4, 5].map(id => net(id)), nets = [...old, ...[6, 7, 8, 9, 10].map(id => net(id, { set: "all", of: id - 5 }))];
  for (let i = 0; i < 5; i++) {
    const n = next(nets, nets.length + 1, old, { looks: 9 }, () => 0.4, "year");
    assert.deepEqual([n.set, n.way, n.looks], ["practice", "year", 9]);
    nets.push(n);
  }
  const mixed = [old[0], old[1], ...nets.slice(-3)], lonely = next(nets, 16, mixed, { looks: 9 }, () => 0.4, "year");
  assert.deepEqual([lonely.set, lonely.of, lonely.way, lonely.looks], ["all", nets.at(-3).id, "year", 9]);
  const back = next(nets, 16, mixed, { looks: 1 }, () => 0.4, "quick");                             // somebody goes back while a twin of the other way is still missing
  assert.deepEqual([back.of, back.way], [nets.at(-3).id, "year"]);
  assert.deepEqual([known(undefined), known("toString"), known("year")], ["quick", "quick", "year"]);
  for (const id of Object.keys(WAYS)) assert.ok(words.ways[id].name && words.ways[id].text && WAYS[id].megabytes && WAYS[id].time, id);
});

test("a person who changes the way sees how far the new one is, in questions and not in networks", () => {
  const old = [1, 2, 3, 4, 5].map(id => ({ id, set: "practice", way: "quick", size: 4e6 })), twins = [6, 7, 8, 9].map(id => ({ id, set: "all", of: id - 5, way: "quick", size: 4e6 })), team = { members: [1, 2, 3, 4, 5] };
  let now;
  for (let s = 0; s <= 120; s += 10) now = way({ nets: [...old, ...twins], team, chosen: "slow", work: [{ id: 10, set: "practice", way: "slow", size: 24e6, done: s / 3600 }] }, NOON + 1e7 + s * 1000);
  near(now.done, 120 / 3600 / 10, 1e-9, "bar");
  near(now.minutes, 600 - 2, 0.5, "ten networks of an hour");
  const done = [...old, ...[11, 12, 13, 14, 15].map(id => ({ id, set: "practice", way: "slow", size: 24e6 }))];
  near(way({ nets: done, team: { members: [11, 12, 13, 14, 15] }, chosen: "slow", work: [] }, NOON + 2e7).done, 0.5, 1e-9, "half of the way");
});

test("a file gets the season, and a straight line only for the networks that began with one", () => {
  const places = [{ name: "weights.0", at: 0, shape: [2, 4] }, { name: "lines", at: 16, shape: [2, 2, 2] }, { name: "season", at: 32, shape: [2, 1, 1] }];
  const file = write(new Uint8Array(36), { layers: [2], members: 2, places }, 2, [new Float32Array(4), new Float32Array(4).fill(1)], {}, { season: -0.5, lines: [null, (c, k) => c * 2 + k] }), v = new DataView(file.buffer);
  assert.deepEqual(Array.from({ length: 10 }, (_, i) => number(v.getUint16(16 + 2 * i, true))), [0, 0, 0, 0, 0, 1, 2, 3, -0.5, -0.5]);
});

test("older nights stand before the others, and only who wants them loads them", async t => {
  const folder = mkdtempSync(join(tmpdir(), "lessons-")), part = (first, last, rows) => {       // two columns, and in the first one the day of the month
    const days = Array.from({ length: rows }, (_, i) => i % 2), body = Buffer.concat([Buffer.from(Int8Array.from([...days.map(d => +first.slice(8) + d), ...days])), Buffer.from(new Float32Array(rows * 7).buffer), Buffer.from(Uint16Array.from(days).buffer)]);
    const packed = gzipSync(body), sum = createHash("sha256").update(packed).digest("hex"), name = `${first}-${sum.slice(0, 8)}.gz`;
    writeFileSync(join(folder, name), packed);
    return { name, bytes: packed.length, rows, nights: [first, last] };
  };
  t.after(() => rmSync(folder, { recursive: true }));
  const yard = gzipSync(Buffer.alloc(24));
  writeFileSync(join(folder, "yard.gz"), yard);
  const parts = [part("2026-10-14", "2026-10-15", 4)], older = [part("2025-01-30", "2025-01-31", 6), part("2026-10-20", "2026-10-21", 2)];
  writeFileSync(join(folder, "index.json"), JSON.stringify({ columns: 2, unit: 1, parts, older, nights: ["2026-10-14", "2026-10-15"], practice_until: "2026-10-14", choice: ["2026-10-14"], exam: ["2026-10-15"], bar: [1, 1], yard: { name: "yard.gz" }, line: { name: "yard.gz" } }));
  const at = pathToFileURL(folder) + "/", few = await lessons(at), all = await lessons(at, () => {}, true);
  assert.deepEqual([few.rows, few.about.nights.length, few.extra], [4, 2, 0]);
  assert.deepEqual([all.rows, all.about.nights, all.extra], [12, ["2025-01-30", "2025-01-31", "2026-10-14", "2026-10-15", "2026-10-20", "2026-10-21"], 8]);
  assert.deepEqual([...all.night], [0, 1, 0, 1, 0, 1, 4, 5, 2, 3, 2, 3]);
  assert.deepEqual([...all.x].filter((_, i) => i % 2 === 0), [30, 31, 30, 31, 30, 31, 20, 21, 14, 15, 14, 15]);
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

test("bar and minutes are right for any number of threads", () => {
  const net = i => ({ id: i + 1, ...i < 5 || i > 9 ? { set: "practice" } : { set: "all", of: i - 4 } }), minutes = 6;                              // one network takes six minutes, a file takes ten of them
  for (const [threads, left] of [[1, 58], [2, 28], [3, 22], [5, 10], [7, 10], [23, 4]]) {
    let now;
    for (let s = 0; s <= 120; s += 10) now = way({ nets: [], work: Array.from({ length: threads }, (_, i) => ({ ...net(i), done: s / 60 / minutes })) }, NOON + s * 1000);
    near(now.minutes, left, 0.1, `${threads} threads, minutes`);
    near(now.done, Math.min(threads, 10) / 30, 1e-9, `${threads} threads, bar`);
  }
  const nets = [0, 1, 2, 3, 4, 5, 6].map(net), team = { members: [1, 2, 3, 4, 5] };                         // seven threads are done with their first network, and four of the second ones do not count
  let now;
  for (let s = 0; s <= 120; s += 10) now = way({ nets, team, work: [7, 8, 9, 10, 11, 12, 13].map(i => ({ ...net(i), done: s / 60 / minutes })) }, NOON + 1000 * (600 + s));
  near(now.minutes, 4, 0.1, "minutes");
  near(now.done, 0.8, 1e-9, "bar");
});

test("when a file goes into the race", () => {
  const file = { sha: "b", ahead: -0.15 }, last = (more = {}) => ({ sha: "a", ahead: -0.14, at: NOON - 2 * HOUR, ...more });
  assert.equal(wish(null, null, NOON).do, "learn");
  assert.equal(wish({ ...file, ahead: -DOOR + 0.001 }, null, NOON).do, "learn");
  assert.equal(wish(file, null, NOON).do, "lock");
  for (const at of [NOON - 2 * HOUR, NOON - DAY]) assert.deepEqual(wish(file, last({ at }), NOON), { do: "race" });          // a little better is not enough, and a second lock on the same day would lose the place in the line
  assert.equal(wish(file, last({ sha: "b" }), NOON).do, "race");
  assert.equal(wish(file, last({ ahead: -0.2 }), NOON).do, "race");
  assert.equal(wish(null, last(), NOON).do, "race");                                                      // a second computer has handed in a file, this one has none yet
  const step = last({ ahead: file.ahead + STEP });
  assert.deepEqual(wish(file, step, NOON), { do: "wait", until: step.at + PAUSE });
  assert.deepEqual(wish(file, { ...step, at: NOON - DAY }, NOON), { do: "wait", until: NOON - DAY + PAUSE });
  assert.equal(wish(file, { ...step, at: NOON - PAUSE }, NOON).do, "lock");
  assert.equal(wish({ ...file, ahead: -0.28 }, last({ ahead: -0.261, at: NOON - PAUSE }), NOON).do, "lock");       // 2% of what is left, as the rules count, and not two points
  assert.equal(wish({ ...file, ahead: -0.275 }, last({ ahead: -0.261, at: NOON - PAUSE }), NOON).do, "race");
  assert.deepEqual(wish(file, null, NOON + 11.8 * HOUR), { do: "wait", until: NOON + 12 * HOUR });        // the file would not be in the box in time
  assert.deepEqual(wish(file, { ...step, at: NOON - DAY }, NOON + 11.8 * HOUR), { do: "wait", until: NOON - DAY + PAUSE });
  assert.equal(wish(file, { ...last({ sha: "b" }), void: true }, NOON).do, "lock");                       // nobody could fetch it, so it counts for nothing
  assert.equal(new Date(firstNight(NOON)).toISOString(), "2026-12-27T00:00:00.000Z");
  assert.equal(new Date(deadline(NOON)).toISOString(), "2026-12-27T06:00:00.000Z");
  assert.equal(new Date(decided(NOON)).toISOString(), "2027-01-03T06:00:00.000Z");
  const nights = [["2026-12-26", true], ["2026-12-27", false], ["2026-12-29", true]].map(([night, valid]) => ({ night, valid })), end = now => new Date(decided(NOON, nights, now)).toISOString().slice(0, 10);
  assert.deepEqual([end(NOON + 2 * DAY), end(NOON + 3 * DAY)], ["2027-01-04", "2027-01-05"]);             // one night does not count, and from the evening of its day on the next one is missing too
});

test("every trouble has its sentence, and a share is said in per cent", () => {
  for (const where of ["engine", "lessons", "room", "check", "wrong", "chain", "refused", "box", "closed", "other"]) assert.doesNotMatch(complaint({ where, text: "why" }), /undefined/, where);
  assert.match(words.learnDone(-0.164, false), /16\.4% less sea/);
  assert.match(words.learnWeak(0.031), /3\.1% more sea/);
});

test("before its program has arrived, the page says the same", () => {
  const page = readFileSync(new URL("../mine.html", import.meta.url), "utf8");
  for (const id of ["learn", "coins", "enter", "sea"]) assert.ok(page.includes(`<li id="${id}"><h2>${words[id]}</h2><p>${words[`${id}0`]}</p>`), id);
  assert.ok(page.includes(`id="go" disabled>${words.go}</button>`) && page.includes(`<h2>${words.nets}</h2>`));
});

test("the four steps say what is true at that moment", () => {
  const begin = { on: false, loading: null, nets: [], file: null, coins: null, need: null, uid: null, busy: null, locks: [], listed: [], way: { done: 0, minutes: null } }, NIGHT = firstNight(NOON);
  const at = (more, now = NOON) => { const s = steps({ ...begin, ...more }, now); return { ...s, text: Object.fromEntries(Object.entries(s).map(([id, x]) => [id, x.text])), states: Object.values(s).map(x => x.state).join("") }; };
  const file = { ahead: -0.16 }, on = { on: true, coldkey: "5C" }, there = { ...on, file, uid: 7, need: 0.0144, coins: 1.98 }, last = { sha: "a", ahead: -0.16, at: NOON, block: 5, sent: true };

  let s = at({});
  assert.deepEqual([s.states, s.text, s.coins.ask], ["0000", { learn: words.learn0, coins: words.coins0, enter: words.enter0, sea: words.sea0 }, false]);
  assert.equal(at({ ...on, loading: 0.4 }).text.learn, words.loading(0.4));
  s = at({ ...on, way: { done: 0.3, minutes: 12 } });
  assert.deepEqual([s.states, s.learn.bar, s.text.learn, s.coins.ask], ["1100", 0.3, words.learnLeft(12), true]);
  assert.deepEqual([at({ ...on, file }).states, at({ ...on, file, next: { do: "learn", weak: true } }).states], ["2100", "1100"]);

  const coins = more => { const { coins, text } = at({ ...on, need: 0.016, coins: 0, ...more }); return [text.coins, coins.ask]; };
  assert.deepEqual(coins({}), [words.coins0, true]);
  assert.deepEqual(coins({ coins: 0.01 }), [words.coinsFew(0.01, 0.016), true]);
  assert.deepEqual(coins({ coins: 2 }), [words.coinsHere(2), false]);
  assert.deepEqual(coins({ coins: 2, need: 3.5 }), [words.coinsDear(2, 3.5), false]);                    // the faucet does not help, waiting does
  assert.deepEqual(coins({ coins: 0, need: 3.5 }), [words.coins0, true]);
  assert.deepEqual(coins({ coins: 1.9, uid: 7 }), [words.coinsDone(7), false]);
  assert.deepEqual(coins({ coins: 0.004, uid: 7, step: "coins", need: 0.0144 }), [words.coinsFew(0.004, 0.0144), true]);          // the place has cost so much that the lock is too dear now
  assert.equal(at({ ...there, coins: 0.004, step: "coins" }).states, "2100");

  const enter = more => at({ ...there, ...more }).text.enter;
  assert.equal(enter({ next: { do: "wait", until: NIGHT } }), words.enterSoon(NIGHT));
  assert.deepEqual([enter({ busy: "lock" }), enter({ busy: "box" })], [words.enterLock, words.enterBox]);
  assert.equal(enter({ last: { ...last, sent: false } }), words.enterFollow(NIGHT + 6 * HOUR));
  assert.equal(enter({ last: { ...last, sent: false, void: true } }), words.enterAgain);
  assert.equal(enter({ last, next: { do: "race" } }), words.enterDone(NOON, -0.16));
  assert.equal(enter({ last, next: { do: "wait", until: NOON + PAUSE } }), `${words.enterDone(NOON, -0.16)} ${words.enterWait(NOON + PAUSE)}`);
  assert.equal(enter({ locks: [{ ...last, block: undefined, sent: false }] }), words.enter0);              // written down, but not on the chain yet

  s = at({ ...there, locks: [last] });                                                                     // just opened, and the chain has not answered yet
  assert.deepEqual([s.states, s.text.sea], ["2221", words.seaWait(NIGHT, decided(NOON), false)]);
  assert.match(at({ ...there, last }, NIGHT + HOUR).text.sea, /^Its first night began on/);
  assert.match(at({ ...there, last }, NIGHT - HOUR).text.sea, /^Its first night begins on/);
  const sea = entry => at({ ...there, last, listed: [{ block: 5, days: [], ...entry }] }).text.sea;
  assert.equal(sea({ status: "ok" }), words.seaWait(NIGHT, decided(NOON), false));
  assert.equal(sea({ status: "waiting", days: ["2026-12-27", "2026-12-28"], ratio: 0.93, asks: 0.02 }), "2 of 5 nights so far. It needs 7.0% less sea than the best file before it, and the rules ask for 2.0% less. On 3 January at the earliest you know whether it earns something.");
  assert.match(at({ ...there, last, listed: [{ block: 5, status: "waiting", days: [], ratio: null }], nights: [{ night: "2026-12-27", valid: false }] }, NIGHT + HOUR).text.sea, /4 January at the earliest/);
  const five = { status: "waiting", days: Array(5), asks: 0.02 };
  assert.match(sea({ ...five, ratio: 1.004 }), /^5 nights so far\. It needs 0\.4% more sea .* You did nothing wrong, .* Thank you for taking part\.$/);
  assert.doesNotMatch(sea({ ...five, ratio: 0.93 }), /nothing wrong|at the earliest/);
  assert.equal(fate({ ...five, ratio: 1.004 }, NOON), words.states.waiting(5, 1.004, 0.02));               // in the table it stays short
  assert.doesNotMatch(at({ ...there, last, listed: [{ block: 5, ...five, days: Array(4) }] }, decided(NOON) + HOUR).text.sea, /at the earliest/);          // a night was left out
  assert.equal(sea({ status: "champion", days: Array(5), share: 0.3 }), words.states.champion(0.3));
  assert.equal(sea({ status: "failed", why: "too close to a file before it" }), "Out. Too close to a file before it");
  assert.equal(fate({ status: "void", days: [] }, NOON), words.states.void);
  assert.doesNotMatch(JSON.stringify([s, sea({ status: "failed" })]), /undefined|NaN/);
});

test("a part of the lessons that arrives damaged is fetched again and never kept", async t => {
  const part = gzipSync(Buffer.from(Float32Array.from([1, 0, 0]).buffer)), sum = createHash("sha256").update(part).digest("hex"), name = `turn-${sum.slice(0, 8)}.gz`, wrong = Buffer.from(part), shelf = new Map();
  wrong[wrong.length - 6] ^= 1;
  let asked = 0, bad = 1;
  const server = createServer((q, r) => { if (q.url.includes("index.json")) return r.end(JSON.stringify({ turn: { name } })); asked++; r.end(bad-- > 0 ? wrong : part); }).listen(0, "127.0.0.1");
  globalThis.caches = { open: async () => ({ match: async url => shelf.has(url) ? new Response(shelf.get(url)) : undefined, put: async (url, r) => { shelf.set(url, Buffer.from(await r.arrayBuffer())); } }) };         // what a browser has
  t.after(() => { delete globalThis.caches; server.close(); });
  await new Promise(done => server.once("listening", done));
  const base = `http://127.0.0.1:${server.address().port}/`, get = async () => [...(await turns(base)).turn];
  assert.deepEqual([await get(), asked], [[1, 0, 0], 2]);
  assert.ok(shelf.get(base + name).equals(part));
  assert.deepEqual([await get(), asked], [[1, 0, 0], 2]);                             // the next visit takes it from the shelf
  shelf.set(base + name, wrong);                                                      // kept by an older version of this page
  assert.deepEqual([await get(), asked], [[1, 0, 0], 3]);
});

// An engine that trains nothing. It says at once what the real one says after some minutes, and what it is told to say.
const engine = new URL(`data:text/javascript,${encodeURIComponent(`
  import { readFileSync } from "node:fs";
  import { parentPort } from "node:worker_threads";
  let lessons;
  const file = (ahead, letter) => { const body = new TextEncoder().encode(letter).buffer; parentPort.postMessage({ file: { body, ahead, lessons, nets: letter, last: { night: "2026-12-20", dense: new Float32Array(3) } } }); };
  parentPort.on("message", what => {
    if ("rest" in what) parentPort.postMessage({ work: [what.rest] });
    if (what.start) {
      lessons = JSON.parse(readFileSync(new URL("index.json", what.start.lessons))).id;
      parentPort.postMessage({ open: { rows: 1, nights: 1, nets: what.start.saved.length, lessons } });
      if (!what.start.saved.length) parentPort.postMessage({ net: { id: 1, set: "practice", mark: -0.1, recipe: {}, lessons, dense: new Float32Array(3) } });
    }
    if (what.threads === 6) {
      for (let id = 11; id < 21; id++) parentPort.postMessage({ net: { id, set: id < 16 ? "practice" : "all", ...id > 15 && { of: id - 5 }, way: "year", mark: -0.2, recipe: {}, lessons, dense: new Float32Array(3) } });
      parentPort.postMessage({ team: { members: [11, 12, 13, 14, 15], ahead: -0.2 } });
    }
    if (what.threads === 9) parentPort.postMessage({ trouble: "It broke." });
    const ready = { 1: [-0.16, "a"], 2: [-0.17, "b"], 3: [-0.25, "c"], 4: [-0.3, "d"] }[what.threads];
    if (ready) file(...ready);
  });`)}`);

// A chain, a box and a public record for one miner, all of them made up, and a clock that can be turned.
function world(t, test = async () => {}) {
  const folder = mkdtempSync(join(tmpdir(), "mine-")), url = pathToFileURL(folder) + "/", miners = [];
  const w = { time: NOON, free: 0, uid: null, lock: null, block: 100, shut: false, closed: false, cut: false, no: null, calls: [], view: null };
  const chain = {
    look: async () => ({ free: w.free, price: 0.0005, uid: w.uid, lock: w.lock, block: w.block, now: w.time }), needs: async () => ({ register: 0.0016, lock: 0.0144 }),
    register: async ({ wallet }) => { w.calls.push(`register ${wallet.hotkey}`); if (w.no) return { ok: false, note: w.no }; w.uid = 7; return { ok: true, block: ++w.block }; },
    lock: async ({ text, after }) => {
      if (w.lock?.text === text && w.lock.block > after) return { ok: true, block: w.lock.block };
      w.calls.push(`lock ${text}`);
      w.lock = { text, at: w.time, block: ++w.block };
      return w.cut ? new Promise(() => {}) : { ok: true, block: w.block };
    },
  };
  const box = {
    cleanName: t => t.toLowerCase().replace(/[^a-z0-9-]/g, ""), address: ({ name, seal }) => `https://box.test/f/${name}/${seal.slice(0, 16)}.onnx`,
    reach: async () => { if (w.closed) throw Object.assign(new Error("no way"), { where: "closed" }); return "door.test"; },
    put: async ({ door, name, hotkey, body }) => { assert.equal(door, "door.test"); if (w.shut) throw new Error("503"); w.calls.push(`put ${name} ${hotkey} ${new TextDecoder().decode(body)}`); },
  };
  const wallet = { newWallet: async () => wallet.openWallet("s1"), openWallet: async secret => { if (!/^s\d$/.test(secret)) throw new Error("damaged"); return { secret, coldkey: `5C${secret}`, hotkey: `5Habcd${secret === "s1" ? "e" : secret}`, words: {} }; } };
  const settings = { network: "test", netuid: 775, lessons: url, record: url + "record-", cores: 4, threads: 5 };
  w.lessons = id => writeFileSync(join(folder, "index.json"), id ? JSON.stringify({ id }) : "{");
  w.listed = line => writeFileSync(join(folder, "record-index.json"), JSON.stringify({ line }));
  w.open = async () => { const store = await openStore(join(folder, "miner")), m = await openMiner({ store, settings, chain, box, wallet, engine, test, hear: v => { w.view = v; }, now: () => w.time, every: 1e9, wait: 30 }); miners.push(m); w.view = m.view; return m; };
  w.until = async what => { for (let i = 0; i < 400; i++) { if (what(w.view)) return; await new Promise(r => setTimeout(r, 10)); } assert.fail(`${what}, ${JSON.stringify(w.view)}`); };
  t.after(async () => { miners.forEach(m => m.close()); await new Promise(r => setTimeout(r, 100)); rmSync(folder, { recursive: true }); });                          // what they were writing down
  w.lessons("old");
  return w;
}

test("the whole life of a miner", async t => {
  const w = world(t), { calls } = w;
  let miner = await w.open();
  assert.equal(miner.wasOn, false);
  assert.equal(w.view.coldkey, undefined);                                           // nothing is made before the button is pressed
  await miner.start();
  await w.until(v => v.nets.length === 1 && v.step === "coins");
  assert.deepEqual([w.view.on, w.view.coldkey, w.view.name, calls.length], [true, "5Cs1", "miner-abcde", 0]);
  assert.ok(await miner.rename("Deniz Feneri!"));
  await miner.threads(1);
  await w.until(v => v.file?.ahead === -0.16);
  await miner.tend();
  assert.deepEqual([w.view.step, calls.length], ["coins", 0]);
  w.free = 0.0159;                                                                   // enough for the place, not for the lock after it
  await miner.tend();
  assert.deepEqual([w.view.step, w.view.coins, calls.length], ["coins", 0.0159, 0]);
  w.free = 2;
  w.closed = true;                                                                   // a provider that closes the box: a place in the subnet, but no lock on a file that nobody could fetch
  await miner.tend();
  assert.deepEqual([calls.length, w.view.trouble.where, w.view.uid, w.view.locks.length], [1, "closed", 7, 0]);
  w.closed = false;
  w.free = 0.0143;                                                                   // the place was so dear that too little is left for the lock: this has to be said, and nothing is tried
  await miner.tend();
  assert.deepEqual([calls.length, w.view.step, w.view.need, w.view.trouble], [1, "coins", 0.0144, null]);
  w.free = 2;
  w.shut = true;                                                                     // the lock stands, but the box does not answer
  await miner.tend();
  assert.equal(calls.length, 2, calls.join());
  assert.equal(calls[0], "register 5Habcde");
  assert.match(calls[1], /^lock lastping1:[0-9a-f]{64}:https:\/\/box\.test\/f\/denizfeneri\/[0-9a-f]{16}\.onnx$/);
  assert.deepEqual([w.view.trouble.where, w.view.locks.map(l => l.sent), w.view.last.sent], ["box", [false], false]);
  await miner.stop();
  miner.close();

  w.shut = false;                                                                    // another visit, on which the file goes where it belongs
  miner = await w.open();
  assert.deepEqual([w.view.on, w.view.name, w.view.file.ahead, w.view.locks.length, w.view.nets.length], [false, "denizfeneri", -0.16, 1, 1]);
  await miner.start();
  await w.until(v => v.open);
  await miner.tend();
  assert.deepEqual([calls.length, calls[2], w.view.step, w.view.last.sent, w.view.trouble], [3, "put denizfeneri 5Habcde a", "race", true, null]);
  assert.deepEqual([w.view.on, w.view.rest], [false, true]);                         // the file is in the race, and the computer rests

  await miner.threads(2);                                                            // a file that is a little better changes nothing: a second lock would go to the end of the line
  await w.until(v => v.file.ahead === -0.17);
  await miner.tend();
  assert.deepEqual([calls.length, w.view.step, w.view.locks.length], [3, "race", 1]);

  const mine = w.lock.text, theirs = notes => `lastping1:x:data:application/octet-stream;base64,${Buffer.from(write(new Uint8Array(), { layers: [], members: 0, places: [] }, 0, [], notes)).toString("base64")}`;
  w.lock = { text: theirs({ practice: "-0.2000", lessons: "old" }), at: w.time, block: 200 };          // a second computer of the same miner had a better one
  await miner.tend();
  assert.deepEqual([w.view.step, w.view.last.ahead, w.view.trouble, calls.length], ["race", -0.2, null, 3]);
  w.lock = { text: theirs({ producer: "somebody" }), at: w.time, block: 201 };                         // a file from another program: hands off
  await miner.tend();
  assert.equal(w.view.trouble.where, "other");
  assert.equal(calls.length, 3);

  w.lock = { text: mine, at: w.time, block: 202 };
  await miner.tend();
  assert.equal(w.view.rest, true);
  await miner.start();                                                               // it rests until somebody wants more
  await miner.tend();
  assert.deepEqual([w.view.on, w.view.rest, calls.length], [true, false, 3]);
  assert.equal((await w.open()).wasOn, true);

  await miner.stop();                                                                // it rests again after another visit, and wakes up as soon as there are new lessons
  miner.close();
  miner = await w.open();
  await miner.start();
  await w.until(v => v.open);
  await miner.tend();
  assert.deepEqual([w.view.on, w.view.rest], [false, true]);
  miner.close();
  miner = await w.open();
  assert.deepEqual([w.view.on, w.view.rest, miner.wasOn], [false, true, false]);
  await miner.tend();
  w.lessons("new");
  await miner.tend();
  assert.equal(w.view.on, false);                                                    // asked a moment ago
  w.time += HOUR;
  await miner.tend();
  await w.until(v => v.open?.lessons === "new");
  await miner.tend();
  assert.deepEqual([w.view.on, w.view.rest, w.view.trouble, calls.length], [true, false, null, 3]);

  w.time += PAUSE;                                                                   // the page is closed just when the chain has taken the next lock
  w.cut = true;
  await miner.threads(3);
  await w.until(v => calls.length === 4 && v.busy === "lock");
  miner.close();
  w.cut = false;
  miner = await w.open();
  await miner.tend();
  assert.deepEqual([calls.length, calls.at(-1), w.view.locks.length, w.view.last.sent, w.view.last.ahead, w.view.trouble], [5, "put denizfeneri 5Habcde c", 2, true, -0.25, null]);

  const empty = createServer((_, r) => r.writeHead(404).end()).listen(0, "127.0.0.1");               // another computer of the same miner wrote a lock, and its file never came
  t.after(() => empty.close());
  await new Promise(r => empty.once("listening", r));
  w.time += PAUSE;
  w.lock = { text: `lastping1:y:http://127.0.0.1:${empty.address().port}/f/x.onnx`, at: w.time, block: 300 };
  w.block = 300;
  await miner.start();
  await miner.threads(4);
  await w.until(v => v.file.ahead === -0.3 && v.step === "race");
  await miner.tend();
  assert.deepEqual([calls.length, w.view.trouble], [5, null]);                        // it may still be on its way
  w.time += 16 * MINUTE;
  await miner.tend();
  assert.deepEqual([calls.length, calls.at(-1), w.view.trouble], [7, "put denizfeneri 5Habcde d", null]);
});

test("who chooses another way wakes the computer, and it rests again when that way has shown what it can do", async t => {
  const w = world(t);
  w.free = 2;
  let miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.file && v.open);
  await miner.tend(); await miner.tend(); await miner.tend();
  assert.deepEqual([w.view.chosen, w.view.on, w.view.rest, w.view.locks.length], ["quick", false, true, 1]);
  await miner.choose("year");
  await w.until(v => v.open);
  await miner.tend();
  assert.deepEqual([w.view.chosen, w.view.on, w.view.rest], ["year", true, false]);      // the file in the race came from the other way
  await miner.threads(6);                                                             // now this way has a team too
  await w.until(v => v.team);
  await miner.tend();
  assert.deepEqual([w.view.on, w.view.rest, w.view.locks.length], [false, true, 1]);
  miner.close();
  miner = await w.open();
  assert.equal(w.view.chosen, "year");
  await miner.start();
  await miner.stop();
  await miner.choose("quick");                                                        // a paused one only remembers it
  assert.deepEqual([w.view.chosen, w.view.on], ["quick", false]);
});

test("a better file waits for its turn without the processor, and new lessons that bring nothing do not keep the computer awake", async t => {
  const w = world(t);
  w.free = 2;
  let miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.file && v.open);
  await miner.tend(); await miner.tend(); await miner.tend();
  assert.deepEqual([w.view.rest, w.view.locks.length], [true, 1]);
  await miner.choose("year");
  await w.until(v => v.open);
  await miner.threads(6);
  await w.until(v => v.team);
  await miner.threads(3);                                                             // -25%, less than three days after the first file
  await w.until(v => v.file?.ahead === -0.25);
  await miner.tend();
  assert.deepEqual([w.view.next.do, w.view.on, w.view.rest, w.view.locks.length], ["wait", false, true, 1]);
  w.time += PAUSE;
  await miner.tend(); await miner.tend();
  assert.deepEqual([w.view.rest, w.view.locks.length], [true, 2]);                    // it goes in while the computer rests
  w.lessons("new");
  w.time += 2 * HOUR;
  await miner.tend();
  await w.until(v => v.open?.lessons === "new");
  assert.equal(w.view.on, true);
  await miner.threads(6);
  await w.until(v => v.team);
  await miner.tend();
  assert.deepEqual([w.view.next.do, w.view.rest, w.view.locks.length], ["race", true, 2]);              // no better file came of it
  w.time += 2 * HOUR;
  await miner.tend();
  assert.equal(w.view.rest, true);
});

test("a finished file that could not be checked yet keeps the computer from its rest", async t => {
  let broken = false;
  const w = world(t, async () => { if (broken) throw new Error("no connection"); });
  w.free = 2;
  const miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.file && v.open);
  await miner.tend(); await miner.tend(); await miner.tend();
  await miner.choose("year");
  await w.until(v => v.open);
  broken = true;
  await miner.threads(3);
  await w.until(v => v.trouble?.where === "check");
  await miner.threads(6);
  await w.until(v => v.team);
  await miner.tend();
  assert.deepEqual([w.view.on, w.view.rest], [true, false]);
  broken = false;
  w.time += 2 * 6e4;
  await miner.tend();
  assert.deepEqual([w.view.file.ahead, w.view.on, w.view.rest], [-0.25, false, true]);
});

test("a file that nobody could fetch in its first night goes in once more", async t => {
  const w = world(t), miner = await w.open();
  w.free = 2;
  w.shut = true;
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.trouble?.where === "box");
  assert.deepEqual([w.calls.length, w.view.last.void], [2, false]);
  w.time = firstNight(NOON) + 6 * HOUR + MINUTE;                                     // the validators have looked for it, and there was nothing
  w.shut = false;
  await miner.tend();
  assert.deepEqual([w.calls.length, w.calls[2], w.calls[3], w.view.locks.length], [4, w.calls[1], "put miner-abcde 5Habcde a", 1]);         // the very same words in a newer block are a new entry
  assert.deepEqual([w.view.last.void, w.view.last.sent, w.view.trouble], [false, true, null]);

  w.time += 9 * HOUR;                                                                // it was handed over, but the public record knows better
  w.listed([{ hotkey: "5Habcde", block: w.lock.block, status: "void", days: [] }, { hotkey: "5Other", block: w.lock.block, status: "champion", days: [] }]);
  await miner.tend();
  assert.equal(w.view.listed.length, 1);
  await miner.tend();
  assert.deepEqual([w.calls.length, w.calls[4], w.view.last.sent], [6, w.calls[1], true]);
});

test("a finished file is checked again when the network failed, and it stays here when it is wrong", async t => {
  let mood = "down", asked = 0;
  const w = world(t, async () => { asked++; if (mood === "down") throw new Error("Failed to fetch"); if (mood === "wrong") throw Object.assign(new Error("Not the same."), { wrong: true }); }), miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.trouble?.where === "check");
  mood = "good";
  await miner.tend();
  assert.deepEqual([asked, w.view.file, w.view.trouble.where], [1, null, "check"]);     // a minute is not much to wait
  w.time += MINUTE;
  await miner.tend();
  assert.deepEqual([asked, w.view.file.ahead, w.view.trouble], [2, -0.16, null]);
  mood = "wrong";
  await miner.threads(2);
  await w.until(v => v.trouble?.where === "wrong");
  w.time += MINUTE;
  await miner.tend();
  assert.deepEqual([asked, w.view.file.ahead, w.view.trouble.where], [3, -0.16, "wrong"]);
  mood = "good";
  await miner.threads(3);
  await w.until(v => v.file.ahead === -0.25);
  assert.equal(w.view.trouble, null);
});

test("another miner moves in", async t => {
  const w = world(t), miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.file);
  await miner.stop();
  await assert.rejects(miner.adopt("nonsense"), /damaged/);
  assert.equal(miner.secret(), "s1");
  await miner.adopt("s2");
  assert.deepEqual([miner.secret(), w.view.name, w.view.nets.length, w.view.file.ahead], ["s2", "miner-bcds2", 1, -0.16]);          // nobody has seen that file, so it is as good as before
  w.free = 2;
  await miner.tend();
  assert.deepEqual([w.calls[0], w.calls[2]], ["register 5Habcds2", "put miner-bcds2 5Habcds2 a"]);
  w.uid = w.lock = null;
  await miner.adopt("s3");
  assert.deepEqual([w.view.nets, w.view.file, w.view.locks, w.view.last, w.view.uid], [[], null, [], null, null]);                 // handed in by two miners it would be a copy
  await miner.tend();
  assert.equal(w.calls.length, 3);
  const again = await w.open();
  assert.deepEqual([again.secret(), w.view.nets, w.view.file], ["s3", [], null]);
});

test("a miner that pauses hands in its finished file, and after a no from the chain it waits", async t => {
  const w = world(t), miner = await w.open();
  await miner.start();
  await miner.threads(1);
  await w.until(v => v.file);
  await miner.stop();
  w.free = 2;
  w.no = "The subnet is full.";
  await miner.tend();
  assert.deepEqual([w.calls.length, w.view.trouble.where, w.view.trouble.text], [1, "refused", "The subnet is full."]);
  w.no = null;
  await miner.tend();
  assert.deepEqual([w.calls.length, w.view.trouble.where], [1, "refused"]);
  w.time += 5 * MINUTE;
  await miner.tend();
  assert.deepEqual([w.calls.length, w.view.on, w.view.last.sent, w.view.trouble], [4, false, true, null]);
});

test("the button may be pressed as often as one likes", async t => {
  const w = world(t), miner = await w.open();
  await Promise.all([miner.start(), miner.stop()]);
  await w.until(v => v.open);
  assert.deepEqual([w.view.on, w.view.work, (await w.open()).wasOn], [false, [true], false]);
  await Promise.all([miner.start(), miner.stop(), miner.start()]);
  await w.until(() => miner.view.work[0] === false);
  assert.deepEqual([miner.view.on, (await w.open()).wasOn, miner.view.nets.length], [true, true, 1]);
});

test("when the lessons do not come or the training breaks, it begins again by itself", async t => {
  const w = world(t), miner = await w.open();
  w.lessons();                                                                       // half a file
  await miner.start();
  await w.until(v => v.trouble);
  assert.deepEqual([w.view.trouble.where, w.view.on, w.view.loading], ["lessons", false, null]);
  w.lessons("old");
  await w.until(v => v.open);
  assert.deepEqual([w.view.on, w.view.trouble], [true, null]);
  await miner.threads(9);
  await w.until(v => v.trouble);
  assert.deepEqual([w.view.trouble, w.view.on], [{ where: "engine", text: "It broke.", at: w.time }, false]);
  await miner.threads(5);
  await w.until(v => v.on && v.open);
  assert.equal(w.view.trouble, null);
});

test("a file of one's own goes the same way, and a weaker one from the button does not take its place", async t => {
  const w = world(t), { calls } = w, body = letter => new TextEncoder().encode(letter).buffer, miner = await w.open();
  w.free = 2;
  assert.equal((await miner.give(body("o"), -0.04, true)).weak, true);               // too weak: nothing happens, and nobody gets a miner for it
  assert.deepEqual([w.view.file, w.view.coldkey], [null, undefined]);
  assert.equal((await miner.give(body("o"), -0.2)).do, "lock");                       // only asked
  assert.deepEqual([w.view.file, calls.length], [null, 0]);
  await miner.give(body("o"), -0.2, true);                                            // the training does not have to run for it
  await w.until(v => v.last?.sent);
  assert.deepEqual([w.view.on, w.view.file.own, w.view.last.ahead, w.view.trouble], [false, true, -0.2, null]);
  assert.equal(calls.length, 3);
  assert.ok(calls[2].startsWith(`put ${w.view.name} 5Habcde o`) && calls[2].includes("-0.2000"));    // its mark goes with it, for the other computers of this miner
  assert.equal(steps(w.view, w.time).learn.text, words.learnOwn(-0.2));

  await miner.start();
  await miner.threads(1);                                                            // -16% from the button
  await new Promise(r => setTimeout(r, 200));
  await miner.tend();
  assert.deepEqual([w.view.file.own, w.view.file.ahead, calls.length], [true, -0.2, 3]);
  assert.equal((await miner.give(body("p"), -0.21, true)).do, "race");                // not 2% better than the last one
  assert.deepEqual(await miner.give(body("p"), -0.3), { do: "wait", until: w.lock.at + PAUSE });
  await miner.threads(3);                                                            // -25%: this one is better
  await w.until(v => v.file.ahead === -0.25);
  assert.equal(w.view.file.own, undefined);
  await miner.give(body("p"), -0.3, true);
  assert.deepEqual(await miner.give(body("q"), -0.28, true), { do: "keep", ahead: -0.3 });   // a better one waits already
  await miner.give(body("q"), -0.31, true);
  assert.equal(w.view.file.ahead, -0.31);
});
