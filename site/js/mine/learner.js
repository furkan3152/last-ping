// One thread, one network at a time. The lessons come in parcels: a copy of all of them for every thread would need too much memory.
import { half } from "./half.js";
import { BATCH, OUT, PARCEL } from "./lessons.js";
import { inside } from "./thread.js";


let program, at, net;

const say = inside(async what => {
  try {
    if (what.program) await load(what);
    else if (what.net) begin(what);
    else if (what.lessons) learn(what);
    else if (what.questions) answer(what);
    else if (what.end) end();
  } catch (e) { say({ trouble: String(e?.message ?? e) }); }
});

async function load({ program: module, columns }) {
  program = (await WebAssembly.instantiate(module, {})).exports;
  at = { columns, x: program.take(PARCEL * columns), y: program.take(PARCEL * 24), days: program.take(PARCEL * 12), rows: program.take(BATCH * 4), out: program.take(PARCEL * OUT * 4) };
  if (!at.out) throw new Error("There is not enough memory for one more thread.");
  say({ ready: true });
}

function begin(what) {
  net = { ...what.net, step: 0 };
  const { layers: [a, b], pairs } = net;
  if (!program.net(at.columns, a, b, pairs, BATCH, net.seed)) throw new Error("There is not enough memory for one more thread.");
  say({ want: 2 });
}

// A parcel has whole steps. The learning rate starts high and ends near zero, along half a wave.
function learn({ lessons: { x, y, days, count }, unit }) {
  const memory = program.memory.buffer, rows = new Int32Array(memory, at.rows, BATCH);
  new Uint8Array(memory, at.x, count * at.columns).set(new Uint8Array(x, 0, count * at.columns));
  new Float32Array(memory, at.y, count * 6).set(new Float32Array(y, 0, count * 6));
  new Float32Array(memory, at.days, count * 3).set(new Float32Array(days, 0, count * 3));
  let sum = 0;
  for (let i = 0; i < count; i += BATCH) {
    for (let k = 0; k < BATCH; k++) rows[k] = i + k;
    const rate = net.rate * (0.5 * (1 + Math.cos(Math.PI * Math.min(net.step / net.steps, 1))) + 1e-3);
    sum += program.step(at.x, 1, unit, at.y, at.days, 0, at.rows, rate, net.decay, net.drop);
    net.step++;
  }
  say({ want: 1, step: net.step, loss: sum / (count / BATCH), back: { x, y, days } }, [x, y, days]);
}

// The weights go into the file in 16 bits, so what is asked from here on is asked of the rounded ones.
function end() {
  const w = new Float32Array(program.memory.buffer, program.weights(), program.size());
  half(w);
  say({ weights: w.slice().buffer });
}

function answer({ questions: { x, count }, unit, tag }) {
  new Uint8Array(program.memory.buffer, at.x, count * at.columns).set(new Uint8Array(x, 0, count * at.columns));
  program.guess(at.x, 1, unit, 0, count, at.out);
  const out = new Float32Array(program.memory.buffer, at.out, count * OUT).slice().buffer;
  say({ answers: out, tag }, [out]);
}
