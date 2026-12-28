// The file of a miner: an empty one made by tools/lessons.py, with the weights of five networks written into their places.
import { bits } from "./half.js";

// `teams` are the weights as learn.c keeps them: matrix, shift, matrix, shift, matrix, shift. `notes` stand in the file as text.
// `more` has what is not learned: `season`, one number for the whole file, and `lines`, the straight line of every network that began with one, or nothing.
export function write(empty, { layers, members, places }, columns, weights, notes = {}, { season = 0, lines = [] } = {}) {
  if (weights.length !== members) throw new Error(`The file needs ${members} networks.`);
  const file = empty.slice(), n = [columns, ...layers, 15];
  let from = 0;
  for (const { name, at, shape } of places) {
    if (name === "season" || name === "lines") {
      const out = new DataView(file.buffer, file.byteOffset + at), size = shape[1] * shape[2];
      for (let m = 0; m < members; m++) for (let i = 0; i < size; i++) out.setUint16((m * size + i) * 2, bits(name === "season" ? season : lines[m] ? lines[m](Math.floor(i / shape[2]), i % shape[2]) : 0), true);
      continue;
    }
    const size = shape.slice(1).reduce((a, b) => a * b), k = +name.split(".")[1], wide = name.startsWith("weights") ? n[k] * n[k + 1] : n[k + 1];
    if (size !== wide || shape[0] !== members) throw new Error(`The place for ${name} has the wrong size.`);
    const out = new DataView(file.buffer, file.byteOffset + at, members * size * 2);
    weights.forEach((w, m) => { for (let i = 0; i < size; i++) out.setUint16((m * size + i) * 2, bits(w[from + i]), true); });
    from += size;
  }
  if (from !== (weights[0]?.length ?? 0)) throw new Error("There are weights without a place.");
  return join(file, ...Object.entries(notes).map(([key, value]) => part(14, join(part(1, text(key)), part(2, text(value))))));      // field 14 of an ONNX model: its notes
}

// What stands in the notes of a file, whoever wrote it. A mark of our own page in it: { practice: "-0.1729", … }.
export function notes(file) {
  const out = {}, words = new TextDecoder();
  for (const [field, model] of parts(file)) if (field === 14) { const [key, value] = [1, 2].map(k => parts(model).find(p => p[0] === k)?.[1]); if (key) out[words.decode(key)] = words.decode(value); }
  return out;
}

// The fields of a protobuf message that hold bytes, one after the other. Whatever else stands there is passed over.
function parts(b) {
  const out = [];
  let at = 0;
  const number = () => { let n = 0; for (let step = 1, v = 128; v & 128 && step < 2 ** 60; step *= 128) { v = b[at++]; n += (v & 127) * step; } return n; };
  while (at < b.length) {
    const head = number(), size = number();
    if (head % 8 === 2) out.push([head >> 3, b.subarray(at, at += size)]); else if (head % 8) break;
  }
  return out;
}

const text = x => new TextEncoder().encode(String(x));

// One field of a protobuf message with these bytes in it.
function part(field, body) {
  const head = [field << 3 | 2];
  for (let n = body.length; ; n >>= 7) { if (n < 128) { head.push(n); break; } head.push(n & 127 | 128); }
  return join(Uint8Array.from(head), body);
}

function join(...parts) {
  const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
}
