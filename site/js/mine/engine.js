// The foreman, in a thread of its own so that the page stays smooth. It has the lessons, hands them out to the learners, keeps every
// finished network, picks the best team of five and says when there is a better file. What to train next stands in plan.js.
import { BATCH, OUT, PARCEL, again, open } from "./lessons.js";
import { ahead, choose, densities } from "./team.js";
import { TEAM, WAYS, known, next, untried } from "./plan.js";
import { inside, spawn } from "./thread.js";
import { write } from "./file.js";
import { bytes } from "../bytes.js";

const RELAXED = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 15, 1, 13, 0, 65, 1, 253, 15, 65, 2, 253, 15, 253, 128, 2, 11]);
const KEEP = 60;                                                         // networks in memory, the best ones
const PROOF = 200;                                                       // questions on which proof.js compares a finished file with the networks in it
const GLIMPSES = 12;                                                     // so often a network is examined while it learns, for the eye only

let L, way, program, wanted = 0, stopped = false, made = 0, given, first, empty, now;           // now: the team that did best in practice, { nets, ahead, choice }
const learners = new Set(), nets = [];

const say = inside(async what => {
  try {
    if (what.start) await start(what.start);
    else if ("threads" in what) crew(what.threads);
    else if ("rest" in what) { stopped = what.rest; for (const l of learners) if (l.net) feed(l); else if (!stopped) take(l); }
  } catch (e) { say({ trouble: String(e?.message ?? e) }); }
});

async function start({ lessons, threads, saved = [], limit = Infinity, recipe, way: chosen }) {
  way = known(chosen);
  const older = [way, ...saved.map(n => known(n.way))].some(w => WAYS[w].older);             // a network of an older visit may still have to learn from all nights
  const here = name => new URL(name, import.meta.url).href;
  const [data, body] = await Promise.all([
    open(lessons, (done, all) => say({ loading: done / all, megabytes: all / 1e6 }), older),
    again(() => bytes(here(WebAssembly.validate(RELAXED) ? "learn-relaxed.wasm" : "learn.wasm")))]);
  L = { ...data, sets: {} };
  const Q = L.questions, last = (L.exam.from / 3) + L.exam.night.indexOf(L.exam.nights - 1);
  L.y6 = new Float32Array(Q.length * 6); L.days3 = new Float32Array(Q.length * 3);
  Q.forEach((r, i) => { L.y6.set(L.y.subarray(r * 6, r * 6 + 6), i * 6); L.days3.set(L.days.subarray(r * 3, r * 3 + 3), i * 3); });
  L.glimpse = Int32Array.from({ length: L.choice.to / 3 + Q.length - last }, (_, i) => i < L.choice.to / 3 ? i : last + i - L.choice.to / 3);         // the nights of the choice and the last one
  L.last = last;
  [program, empty] = [await WebAssembly.compile(body), await data.file()];
  made = Math.max(0, ...saved.map(n => n.id));
  for (const n of saved) if (n.lessons === L.about.id) keep(n); else say({ drop: n.id });     // marks from other nights cannot be compared
  given = limit;
  first = recipe;
  say({ open: { rows: L.rows, nights: L.about.nights.length, nets: nets.length, lessons: L.about.id } });
  if (nets.length) teams();
  crew(threads);
}

// The rows that a network learns from. Practice stops before the nights of the home exam, so those stay unknown. The final networks learn from everything.
// Which nights these are is up to the way of learning.
function lessonsOf({ way, set }) {
  return L.sets[`${known(way)} ${set}`] ??= (() => {
    const { about, night } = L, end = set === "practice" ? about.nights.indexOf(about.practice_until) : Infinity, from = WAYS[known(way)].older ? 0 : L.extra;          // the older parts stand first
    return Int32Array.from(night, (_, r) => r).filter(r => r >= from && night[r] <= end);
  })();
}

const straight = net => Boolean(WAYS[known(net.way)].line);

// What the straight line says about a question: the two numbers of the place for each of the three times.
function along(r, to, at) {
  const n = L.columns, { line, unit } = L;
  for (let k = 0; k < 6; k++) to[at + k] = line[n * 6 + k];
  for (let c = 0; c < n; c++) { const v = L.x[r * n + c] * unit; if (v) for (let k = 0; k < 6; k++) to[at + k] += v * line[c * 6 + k]; }
}

// --- learners ---------------------------------------------------------------------------------------------------

function crew(n) {
  wanted = n;
  while (learners.size < n) hire();
  for (const l of [...learners].slice(n)) { l.stop(); learners.delete(l); }          // what it was training is lost, a few minutes at most
  report();
}

function hire() {
  const l = { net: null, spare: [], order: null, at: 0, issued: 0 };
  Object.assign(l, spawn(new URL("learner.js", import.meta.url), what => hear(l, what), e => lose(l, e)));
  learners.add(l);
  l.say({ program, columns: L.columns });
}

// A thread that breaks is replaced by fewer, not by more: most of the time there was too little memory.
function lose(l, why) {
  l.stop(); learners.delete(l);
  if (learners.size) { wanted = learners.size; report(); } else say({ trouble: String(why?.message ?? why) });
}

function hear(l, what) {
  if (what.trouble) return lose(l, new Error(what.trouble));
  if (what.back) l.spare.push(what.back);
  if (what.ready) take(l);
  if (what.want) {
    if (what.step) { l.done = what.step; l.loss = what.loss; report(); }
    l.owed += what.want;
    feed(l);
    if (what.step === l.net.steps) l.say({ end: true });
    else if (l.net.set === "practice" && !l.left && what.step * GLIMPSES >= l.net.steps * (l.glimpses + 1)) { l.glimpses++; examine(l, L.glimpse); }
  }
  if (what.weights) {
    const w = l.net.weights = new Float32Array(what.weights);
    if (straight(l.net)) for (let k = 0; k < 6; k++) w[w.length - OUT + (k >> 1) * (OUT / 3) + k % 2] += L.line[L.columns * 6 + k];      // what the line always adds
    examine(l, null);
  }
  if (what.answers) answered(l, new Float32Array(what.answers), what.tag);
}

// While everybody rests, a learner gets nothing more to do and keeps what it has learned so far.
function feed(l) { for (; !stopped && l.owed && l.issued < l.net.steps; l.owed--) l.say(...parcel(l)); }

// Ask a network the questions of the home exam: some of them while it learns, all of them at the end.
function examine(l, some) {
  l.some = some;
  l.answers = new Float32Array((some ?? L.questions).length * OUT);
  l.left = Math.ceil(l.answers.length / OUT / PARCEL);
  l.round = (l.round ?? 0) + 1;
  for (let i = 0; i < l.answers.length / OUT; i += PARCEL) l.say(...questions(some, i, l.round));
}

const line6 = new Float32Array(6);

function answered(l, answers, { from, round }) {
  if (round !== l.round) return;                                         // the end came before the answers of the last glimpse
  l.answers.set(answers.subarray(0, Math.min(answers.length, l.answers.length - from * OUT)), from * OUT);
  if (--l.left) return;
  if (straight(l.net)) for (let i = 0; i < l.answers.length / OUT; i++) {                     // the network learned only what the line leaves open
    along(L.questions[l.some ? l.some[i] : i], line6, 0);
    for (let k = 0; k < 6; k++) l.answers[i * OUT + (k >> 1) * (OUT / 3) + k % 2] += line6[k];
  }
  if (!l.some) return finish(l);
  const n = L.choice.to / 3, dense = densities(l.answers.subarray(0, n * OUT), L.y6, L.days3), last = l.answers.slice(n * OUT);
  say({ glimpse: { id: l.net.id, done: l.done / l.net.steps, mark: ahead([dense], L.choice), last } }, [last.buffer]);
}

function take(l) {
  if (stopped || given <= 0) { l.net = null; return report(); }
  given--;
  const net = next(nets.concat([...learners].map(x => x.net).filter(Boolean)), ++made, now?.nets, first, undefined, way);
  const set = lessonsOf(net), rows = set.length, passes = Math.max(1, Math.round(net.looks / rows));
  l.net = { ...net, steps: passes * Math.floor(rows / BATCH) };
  l.order = set.slice(); l.chance = chance(net.seed); l.at = Infinity; l.issued = l.done = l.owed = l.glimpses = l.left = 0;
  l.say({ net: l.net });
  report();
}

function finish(l) {
  const one = { ...l.net, lessons: L.about.id, dense: densities(l.answers, L.y6, L.days3), last: l.answers.slice(L.last * OUT) };
  l.net = null;
  keep(one, () => say({ net: one }));
  teams();
  take(l);
}

// --- the pool, the team and the file ------------------------------------------------------------------------------

const cut = (net, part) => net.dense.subarray(part.from, part.to);

// `told` comes before a network has to go again, so that it is not written down afterwards.
function keep(net, told = () => {}) {
  if (net.set === "practice") net.mark = ahead([cut(net, L.choice)], L.choice);
  nets.push(net);
  told();
  if (nets.length <= KEEP) return;
  const fresh = n => n.set === "practice" && known(n.way) === way && nets.filter(x => x.set === "practice" && known(x.way) === way).length <= TEAM;          // a new way has to show what it can do
  const extra = nets.filter(n => !fresh(n) && !now?.nets.some(x => x === n || x.id === n.of)), worst = extra.find(n => n.set === "all") ?? extra.sort((a, b) => b.mark - a.mark)[0];
  nets.splice(nets.indexOf(worst), 1);
  say({ drop: worst.id });
}

// Where the straight line stands in the file: row c, and of five numbers for each time only the first two, the place. What it always adds is in the shifts.
const line = (c, k) => k % 5 < 2 ? L.line[c * 6 + (k / 5 | 0) * 2 + k % 5] : 0;

// The way that the networks of a file have learned. The best five may come from several ways, and then all of them are named.
const wayOf = nets => [...new Set(nets.map(n => known(n.way)))].sort().join("+");

// 1 in the middle of July, -1 in the middle of January, as in tools/lessons.py. A file is not told the date, so it gets the season in which it will be in the race, two weeks from now.
const AHEAD = 14 * 864e5, season = now => { const t = now + AHEAD; return Math.cos(2 * Math.PI * ((t - Date.UTC(new Date(t).getUTCFullYear(), 0, 1)) / 864e5 - 196) / 365); };

// A new team has to be better by a thousandth, or the file would change for nothing. And it waits until the file of the present team is there, except
// once: when a way that was chosen later has shown what it can do, it does not wait for a file from the old one.
function teams() {
  const pool = nets.filter(n => n.set === "practice");
  if (pool.length) {
    const shown = !untried(nets, way), c = choose(pool.map(n => cut(n, L.choice)), L.choice, TEAM);
    if (!now || c.team.length > now.nets.length || (now.file || shown && !now.shown) && c.ahead < now.choice - 0.001) {
      const team = c.team.map(i => pool[i]);
      now = { nets: team, shown, choice: c.ahead, ahead: ahead(team.map(n => cut(n, L.exam)), L.exam) };
      say({ team: { ahead: now.ahead, choice: now.choice, members: team.map(n => n.id), last: team.map(n => n.last) } });
    }
    now.shown = shown;
  }
  const finals = now?.nets.length === TEAM && now.nets.map(n => nets.find(x => x.of === n.id));
  const name = finals && finals.every(Boolean) && finals.map(n => n.id).join(" ");
  if (!name || name === now.file) return;
  now.file = name;
  const from = L.last * 3, night = L.about.exam.at(-1), own = wayOf(finals), notes = { lessons: L.about.id, way: own, learned_until: L.about.nights.at(-1), practice: now.ahead.toFixed(4) };
  const made = at => write(empty, L.about.file, L.columns, finals.map(n => n.weights), notes, { season: season(at), lines: finals.map(n => straight(n) && line) }), body = made(Date.now());
  const trial = made(Date.parse(night) - AHEAD);                          // the same file as it would have been for the last night, because the check asks it about that one
  const dense = Float32Array.from({ length: PROOF * 3 }, (_, i) => finals.reduce((s, n) => s + n.dense[from + i], 0) / TEAM);            // the first questions of the last night
  say({ file: { body: body.buffer, trial: trial.buffer, ahead: now.ahead, nets: name, way: own, lessons: L.about.id, last: { night, record: L.about.record, dense } } }, [body.buffer, trial.buffer]);
}

// --- parcels -----------------------------------------------------------------------------------------------------

const room = () => ({ x: new ArrayBuffer(PARCEL * L.columns), y: new ArrayBuffer(PARCEL * 24), days: new ArrayBuffer(PARCEL * 12) });

function parcel(l) {
  const { x, y, days } = l.spare.pop() ?? room(), to = { x: new Int8Array(x), y: new Float32Array(y), days: new Float32Array(days) }, n = L.columns;
  const count = Math.min(PARCEL, (l.net.steps - l.issued) * BATCH), from = straight(l.net), rests = from && (L.lines ??= new Float32Array(L.rows * 6).fill(NaN));          // worked out once for every row
  for (let i = 0; i < count; i += BATCH) {
    if (!(l.at + BATCH <= l.order.length)) { mix(l.order, l.chance); l.at = 0; }
    for (let k = 0; k < BATCH; k++) {
      const r = l.order[l.at++], j = i + k;
      to.x.set(L.x.subarray(r * n, r * n + n), j * n);
      to.y.set(L.y.subarray(r * 6, r * 6 + 6), j * 6);
      if (from) { if (Number.isNaN(rests[r * 6])) along(r, rests, r * 6); for (let k = 0; k < 6; k++) to.y[j * 6 + k] -= rests[r * 6 + k]; }
      to.days.set(L.days.subarray(r * 3, r * 3 + 3), j * 3);
    }
  }
  l.issued += count / BATCH;
  return [{ lessons: { x, y, days, count }, unit: L.unit }, [x, y, days]];
}

function questions(some, from, round) {
  const count = Math.min(PARCEL, (some ?? L.questions).length - from), n = L.columns, x = new Int8Array(count * n);
  for (let i = 0; i < count; i++) { const r = L.questions[some ? some[from + i] : from + i]; x.set(L.x.subarray(r * n, r * n + n), i * n); }
  return [{ questions: { x: x.buffer, count }, unit: L.unit, tag: { from, round } }, [x.buffer]];
}

// What everybody is doing, at most five times a second.
let told = 0, waiting;
function report() {
  clearTimeout(waiting);
  const wait = told + 200 - Date.now();
  if (wait > 0) return void (waiting = setTimeout(report, wait));
  told = Date.now();
  say({ work: [...learners].map(l => l.net && { id: l.net.id, set: l.net.set, of: l.net.of, done: l.done / l.net.steps, way: l.net.way, size: l.net.looks, looks: l.done * BATCH, loss: l.loss }), nets: nets.length });
}

function mix(list, dice) { for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(dice() * (i + 1)), t = list[i]; list[i] = list[j]; list[j] = t; } }

// Chance that starts the same way for the same seed.
function chance(a) {
  return () => { a = a + 0x6d2b79f5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
