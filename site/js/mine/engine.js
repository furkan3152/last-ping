// The foreman, in a thread of its own so that the page stays smooth. It has the lessons, hands them out to the learners, keeps every
// finished network, picks the best team of five and says when there is a better file. What to train next stands in plan.js.
import { BATCH, OUT, PARCEL, again, open } from "./lessons.js";
import { ahead, choose, densities, marks } from "./team.js";
import { RECIPE, TEAM, next } from "./plan.js";
import { inside, spawn } from "./thread.js";
import { write } from "./file.js";
import { bytes } from "../bytes.js";

const RELAXED = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 15, 1, 13, 0, 65, 1, 253, 15, 65, 2, 253, 15, 253, 128, 2, 11]);
const KEEP = 60;                                                         // networks in memory, the best ones
const PROOF = 200;                                                       // questions on which proof.js compares a finished file with the networks in it
const GLIMPSES = 12;                                                     // so often a network is examined while it learns, for the eye only

let L, program, wanted = 0, stopped = false, made = 0, given, first, empty, now;           // now: the team that did best in practice, { nets, ahead, choice }
const learners = new Set(), nets = [];

const say = inside(async what => {
  try {
    if (what.start) await start(what.start);
    else if ("threads" in what) crew(what.threads);
    else if ("rest" in what) { stopped = what.rest; for (const l of learners) if (l.net) feed(l); else if (!stopped) take(l); }
  } catch (e) { say({ trouble: String(e?.message ?? e) }); }
});

async function start({ lessons, threads, saved = [], limit = Infinity, recipe }) {
  const here = name => new URL(name, import.meta.url).href;
  const [data, body] = await Promise.all([
    open(lessons, (done, all) => say({ loading: done / all, megabytes: all / 1e6 })),
    again(() => bytes(here(WebAssembly.validate(RELAXED) ? "learn-relaxed.wasm" : "learn.wasm")))]);
  L = { ...data, sets: { practice: until(data, data.about.practice_until), all: until(data, data.about.nights.at(-1)) } };
  const Q = L.questions, last = (L.exam.from / 3) + L.exam.night.indexOf(L.exam.nights - 1);
  L.y6 = new Float32Array(Q.length * 6); L.days3 = new Float32Array(Q.length * 3);
  Q.forEach((r, i) => { L.y6.set(L.y.subarray(r * 6, r * 6 + 6), i * 6); L.days3.set(L.days.subarray(r * 3, r * 3 + 3), i * 3); });
  L.glimpse = Int32Array.from({ length: L.choice.to / 3 + Q.length - last }, (_, i) => i < L.choice.to / 3 ? i : last + i - L.choice.to / 3);         // the nights of the choice and the last one
  L.last = last;
  [program, empty] = [await WebAssembly.compile(body), await data.file()];
  made = Math.max(0, ...saved.map(n => n.id));
  for (const n of saved) if (n.lessons === L.about.id) keep(n); else say({ drop: n.id });      // marks from other nights cannot be compared
  given = limit;
  first = { ...RECIPE, ...recipe };
  say({ open: { rows: L.rows, nights: L.about.nights.length, nets: nets.length, lessons: L.about.id } });
  if (nets.length) teams();
  crew(threads);
}

// Practice stops before the nights of the home exam, so those stay unknown. The final networks learn from everything.
function until({ about, night }, last) {
  const end = about.nights.indexOf(last);
  return Int32Array.from(night, (_, r) => r).filter(r => night[r] <= end);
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
  if (what.weights) { l.net.weights = new Float32Array(what.weights); examine(l, null); }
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

function answered(l, answers, { from, round }) {
  if (round !== l.round) return;                                         // the end came before the answers of the last glimpse
  l.answers.set(answers.subarray(0, Math.min(answers.length, l.answers.length - from * OUT)), from * OUT);
  if (--l.left) return;
  if (!l.some) return finish(l);
  const n = L.choice.to / 3, dense = densities(l.answers.subarray(0, n * OUT), L.y6, L.days3), last = l.answers.slice(n * OUT);
  say({ glimpse: { id: l.net.id, done: l.done / l.net.steps, mark: ahead([dense], L.choice), last } }, [last.buffer]);
}

function take(l) {
  if (stopped || given <= 0) { l.net = null; return report(); }
  given--;
  const net = next(nets.concat([...learners].map(x => x.net).filter(Boolean)), ++made, now?.nets, first);
  const rows = L.sets[net.set].length, passes = Math.max(1, Math.round(net.looks / rows));
  l.net = { ...net, steps: passes * Math.floor(rows / BATCH) };
  l.order = L.sets[net.set].slice(); l.chance = chance(net.seed); l.at = Infinity; l.issued = l.done = l.owed = l.glimpses = l.left = 0;
  l.say({ net: l.net });
  report();
}

function finish(l) {
  const one = { ...l.net, lessons: L.about.id, dense: densities(l.answers, L.y6, L.days3), last: l.answers.slice(L.last * OUT) };
  l.net = null;
  keep(one);
  say({ net: one });
  teams();
  take(l);
}

// --- the pool, the team and the file ------------------------------------------------------------------------------

const cut = (net, part) => net.dense.subarray(part.from, part.to);

function keep(net) {
  if (net.set === "practice") net.mark = ahead([cut(net, L.choice)], L.choice);
  nets.push(net);
  if (nets.length <= KEEP) return;
  const extra = nets.filter(n => !now?.nets.some(x => x === n || x.id === n.of)), worst = extra.find(n => n.set === "all") ?? extra.sort((a, b) => b.mark - a.mark)[0];
  nets.splice(nets.indexOf(worst), 1);
  say({ drop: worst.id });
}

// A new team has to be better by a thousandth, or the file would change for nothing. And it waits until the file of the present team is there.
function teams() {
  const pool = nets.filter(n => n.set === "practice");
  if (pool.length) {
    const c = choose(pool.map(n => cut(n, L.choice)), L.choice, TEAM);
    if (!now || c.team.length > now.nets.length || now.file && c.ahead < now.choice - 0.001) {
      const team = c.team.map(i => pool[i]);
      now = { nets: team, choice: c.ahead, ahead: ahead(team.map(n => cut(n, L.exam)), L.exam) };
      say({ team: { ahead: now.ahead, choice: now.choice, members: team.map(n => n.id), last: team.map(n => n.last) } });
    }
  }
  const finals = now?.nets.length === TEAM && now.nets.map(n => nets.find(x => x.of === n.id));
  const name = finals && finals.every(Boolean) && finals.map(n => n.id).join(" ");
  if (!name || name === now.file) return;
  now.file = name;
  const notes = { lessons: L.about.id, learned_until: L.about.nights.at(-1), practice: now.ahead.toFixed(4) };
  const body = write(empty, L.about.file, L.columns, finals.map(n => n.weights), notes), from = L.last * 3;
  const dense = Float32Array.from({ length: PROOF * 3 }, (_, i) => finals.reduce((s, n) => s + n.dense[from + i], 0) / TEAM);            // the first questions of the last night
  say({ file: { body: body.buffer, ahead: now.ahead, nets: name, lessons: L.about.id, last: { night: L.about.exam.at(-1), record: L.about.record, dense } } }, [body.buffer]);
}

// --- parcels -----------------------------------------------------------------------------------------------------

const room = () => ({ x: new ArrayBuffer(PARCEL * L.columns), y: new ArrayBuffer(PARCEL * 24), days: new ArrayBuffer(PARCEL * 12) });

function parcel(l) {
  const { x, y, days } = l.spare.pop() ?? room(), to = { x: new Int8Array(x), y: new Float32Array(y), days: new Float32Array(days) }, n = L.columns;
  const count = Math.min(PARCEL, (l.net.steps - l.issued) * BATCH);
  for (let i = 0; i < count; i += BATCH) {
    if (!(l.at + BATCH <= l.order.length)) { mix(l.order, l.chance); l.at = 0; }
    for (let k = 0; k < BATCH; k++) {
      const r = l.order[l.at++], j = i + k;
      to.x.set(L.x.subarray(r * n, r * n + n), j * n);
      to.y.set(L.y.subarray(r * 6, r * 6 + 6), j * 6);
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
  say({ work: [...learners].map(l => l.net && { id: l.net.id, set: l.net.set, of: l.net.of, done: l.done / l.net.steps, looks: l.done * BATCH, loss: l.loss }), nets: nets.length });
}

function mix(list, dice) { for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(dice() * (i + 1)), t = list[i]; list[i] = list[j]; list[j] = t; } }

// Chance that starts the same way for the same seed.
function chance(a) {
  return () => { a = a + 0x6d2b79f5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
