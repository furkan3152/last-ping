// One whole night once more, on the visitor's own device: every question to every file, every answer, score and share compared
// with the record. The same steps as `lastping verify`.
import { HOURS } from "./data.js";
import { density } from "./area.js";
import { session } from "./model.js";

const REACH = HOURS.map(h => 260 / 24 * (h + 3)), SPREAD = 0.01;                       // as in src/lastping/score.py
const FULL_PAY = Math.log(4 / 3), HALF_LIFE_DAYS = 30;                                 // as in src/lastping/config.py
const text = new TextEncoder(), node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };

async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r;
}

// --- numpy files: a .npz is a zip of .npy ----------------------------------------------------------------------

async function npz(url) {
  const buffer = await (await get(url)).arrayBuffer(), v = new DataView(buffer), out = {};
  let end = buffer.byteLength - 22;
  while (v.getUint32(end, true) !== 0x06054b50) end--;
  for (let n = v.getUint16(end + 10, true), at = v.getUint32(end + 16, true); n; n--) {
    const [size, start] = [v.getUint32(at + 20, true), v.getUint32(at + 42, true)], [a, b, c] = [28, 30, 32].map(k => v.getUint16(at + k, true));
    const name = new TextDecoder().decode(new Uint8Array(buffer, at + 46, a)), from = start + 30 + v.getUint16(start + 26, true) + v.getUint16(start + 28, true);
    const packed = new Blob([new Uint8Array(buffer, from, size)]);
    out[name.replace(".npy", "")] = npy(await (v.getUint16(at + 10, true) ? new Response(packed.stream().pipeThrough(new DecompressionStream("deflate-raw"))) : packed).arrayBuffer());
    at += 46 + a + b + c;
  }
  return out;
}

function npy(buffer) {
  const v = new DataView(buffer), from = v.getUint8(6) > 1 ? 12 : 10, n = from === 12 ? v.getUint32(8, true) : v.getUint16(8, true);
  const head = new TextDecoder().decode(new Uint8Array(buffer, from, n)), body = buffer.slice(from + n);
  const kind = /'descr': '([^']+)'/.exec(head)[1], shape = /'shape': \(([^)]*)\)/.exec(head)[1].split(",").filter(s => s.trim()).map(Number);
  if (kind[1] === "U") {
    const letters = new Uint32Array(body), size = +kind.slice(2);
    return { kind: "text", shape, values: Array.from({ length: letters.length / size }, (_, i) => String.fromCodePoint(...letters.subarray(i * size, (i + 1) * size)).replace(/\0+$/, "")) };
  }
  return { kind, shape, values: new ({ "<f4": Float32Array, "<f8": Float64Array, "<i8": BigInt64Array, "|i1": Int8Array }[kind])(body) };
}

// SHA-256 of names, types, shapes and values, as content_hash in src/lastping/geo.py
async function contentHash(arrays) {
  const parts = Object.keys(arrays).sort().flatMap(name => {
    const { kind, shape, values } = arrays[name], body = kind === "text" ? text.encode(values.join("\0")) : new Uint8Array(values.buffer);
    return [text.encode(`${name}|${kind}|(${shape.join(", ")}${shape.length === 1 ? "," : ""})|${body.length}|`), body];
  });
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256", await new Blob(parts).arrayBuffer()))].map(b => b.toString(16).padStart(2, "0")).join("");
}
const words = list => ({ kind: "text", shape: [list.length], values: list });

// --- the rules -----------------------------------------------------------------------------------------------------

function score(maps, ellipses, truth) {
  let sum = 0, known = 0;
  truth.forEach(({ xy }, h) => {
    const floor = SPREAD / (Math.PI * REACH[h] ** 2);
    for (let i = 0; i < xy.shape[0]; i++) {
      const [x, y] = xy.values.subarray(i * 2, i * 2 + 2);
      if (Number.isNaN(x)) continue;
      const at = (i * HOURS.length + h) * ellipses * 6, map = Array.from({ length: ellipses }, (_, k) => maps.subarray(at + k * 6, at + k * 6 + 6));
      sum -= Math.log((1 - SPREAD) * density(map, x, y) + floor);
      known++;
    }
  });
  return sum / known;
}

// Only the step below the best earlier file is paid, on the latest 14 nights after the newest champion's lock, and less with time.
export function shares({ line, scores }) {
  const on = line.filter(e => e.base || e.status === "champion"), newest = Math.max(...on.filter(e => !e.base).map(e => e.locked_at * 1000));
  const nights = Object.keys(scores).sort().filter(n => Date.parse(n) > newest).slice(-14), out = {};
  let best = Infinity, total = 0;
  if (nights.length) for (const e of on) {
    const mean = nights.reduce((s, n) => s + (scores[n][e.key] ?? scores[n][on[0].key])[0], 0) / nights.length;
    if (!e.base && mean < best) {
      const age = (Date.parse(nights.at(-1)) - Date.parse(e.days.at(-1))) / 864e5;
      total += out[e.key] = (best - mean) / FULL_PAY * 0.5 ** (age / HALF_LIFE_DAYS);
    }
    best = Math.min(best, mean);
  }
  for (const k in out) out[k] /= Math.max(1, total);
  return out;
}

async function answer(source, sha, inputs, n, tell) {
  const { ort, model } = await session(source, sha), all = [];
  let seen = performance.now();
  for (let i = 0; i < n; i++) {
    const feed = Object.fromEntries(model.inputNames.map(k => {
      const { values, shape } = inputs["in_" + k], size = values.length / n;
      return [k, new ort.Tensor("float32", values.subarray(i * size, (i + 1) * size), [1, ...shape.slice(1)])];
    }));
    all.push(Float32Array.from((await model.run(feed)).maps.data));
    if (performance.now() - seen > 60) { tell(i); await new Promise(r => setTimeout(r)); seen = performance.now(); }
  }
  const maps = new Float32Array(n * all[0].length);
  all.forEach((v, i) => maps.set(v, i * v.length));
  return maps;
}

// Calls `tell` with every row as soon as it is known.
export async function check(source, night, tell) {
  const at = `${source.base}nights/${night}/`, t0 = performance.now();
  const [note, old, { note: _, ...asked }, ...truth] = await Promise.all([get(at + "night.json").then(r => r.json()), get(at + "scores.json").then(r => r.json()),
    npz(at + "package.npz"), ...HOURS.map(h => npz(`${at}truth-${h}.npz`))]);
  const n = asked.code.shape[0], files = source.index.line.filter(e => note.files[e.key] && note.answers[e.key]), rows = [];
  const sealed = await contentHash(asked) === note.package
    && await contentHash({ package: words([note.package]), keys: words(Object.keys(note.answers).sort()), answers: words(Object.keys(note.answers).sort().map(k => note.answers[k])) }) === note.fingerprint;
  for (const e of files) {
    const { maps: was } = await npz(`${at}maps/${e.key}.npz`), k = was.shape[2], row = { key: e.key, recorded: old[e.key].score, far: 0, ran: true };
    let maps = was.values, own = k;
    try {
      tell({ key: e.key, done: 0, of: n });
      maps = await answer(source, note.files[e.key], asked, n, i => tell({ key: e.key, done: i, of: n }));
      own = maps.length / n / HOURS.length / 6;
    } catch (problem) {
      if (!/^404/.test(problem.message)) throw problem;
      row.ran = false;                                                                   // its owner has not shown the file yet
    }
    row.same = await contentHash({ maps: was }) === note.answers[e.key];
    for (let i = 0; i < n * HOURS.length; i++) for (let j = 0; j < Math.min(k, own) * 6; j++) {
      const a = maps[i * own * 6 + j], b = was.values[i * k * 6 + j], d = Math.abs(a - b);
      if (d > 0.01 + 0.001 * Math.abs(b)) row.same = false;
      if (j % 6 > 0 && j % 6 < 5) row.far = Math.max(row.far, d);
    }
    row.score = score(maps, own, truth);
    row.right = row.same && Math.abs(row.score - row.recorded) < 1e-3;
    rows.push(row);
    tell({ row });
  }
  const paid = shares(source.index), fair = source.index.line.every(e => Math.abs((paid[e.key] ?? 0) - (e.share ?? 0)) < 1e-3);
  return { night, questions: n, rows, sealed, fair, right: sealed && fair && rows.every(r => r.right), seconds: (performance.now() - t0) / 1000 };
}

// --- on the page -----------------------------------------------------------------------------------------------------

export function checker(button, box, source, night) {
  button.onclick = async () => {
    const state = node("p", { role: "status" }, "Fetching the questions…"), body = node("tbody"), number = v => v.toLocaleString("en-US");
    const head = ["File", "Answers on your device", "Score here", "In the record"].map((t, i) => node("th", { scope: "col", className: i > 1 ? "n" : "" }, t));
    button.disabled = true;
    box.replaceChildren(state, node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...head)), body)));
    try {
      const r = await check(source, night, ({ key, done, of, row }) => {
        if (!row) { state.textContent = `${source.name(key)}: ${number(done)} of ${number(of)} buoys`; return; }
        body.append(node("tr", { className: row.right ? "" : "bad" }, node("th", { scope: "row" }, source.name(row.key)),
          node("td", {}, row.ran ? (row.same ? "the same" : `different, up to ${row.far.toFixed(1)} km`) : "its owner has not shown the file yet, so its published answers were marked"),
          node("td", { className: "n", title: "Score here" }, row.score.toFixed(4)), node("td", { className: "n", title: "In the record" }, row.recorded.toFixed(4))));
      });
      const ran = r.rows.filter(x => x.ran).length;
      state.textContent = `${number(r.questions)} questions, ${ran} files, ${number(r.questions * ran * HOURS.length)} maps in ${Math.round(r.seconds)} seconds on this device. `
        + (r.right ? "Questions, answers, scores and shares are the published ones."
          : ["Something does not match the record.", !r.sealed && "The fingerprint of the night is another one.", !r.fair && "The shares do not follow from the scores."].filter(Boolean).join(" "));
      state.className = r.right ? "good" : "bad";
    } catch (e) {
      console.error(e);
      state.textContent = `This did not work here: ${e.message}`;
      state.className = "bad";
    }
    button.disabled = false;
  };
}
