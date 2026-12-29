// The first look of the validators at a file: only standard ONNX, everything inside it, no dice, one output. The same rules as check() in src/lastping/sandbox.py.
// Gives a sentence about what is wrong, or nothing.
const RANDOM = ["RandomNormal", "RandomNormalLike", "RandomUniform", "RandomUniformLike", "Multinomial", "Bernoulli"];
const text = b => new TextDecoder().decode(b ?? new Uint8Array());

export function odd(body) {
  const model = fields(new Uint8Array(body)), [graph] = all(model, 7);
  if (!graph) return "It is not a model in the format ONNX.";
  if (all(model, 25).length) return "It has functions of its own, and only standard operators are allowed.";
  return walk(fields(graph)) ?? (all(fields(graph), 12).map(o => text(all(fields(o), 1)[0])).join() === "maps" ? undefined : "It has to have exactly one output, and that is called maps.");
}

function walk(graph) {
  const sparse = s => [...all(fields(s), 1), ...all(fields(s), 2)];
  if ([...all(graph, 5), ...all(graph, 15).flatMap(sparse)].some(outside)) return "Some of its weights are kept outside the file.";
  for (const node of all(graph, 1).map(fields)) {
    const [kind, home] = [4, 7].map(k => text(all(node, k)[0]));
    if (!["", "ai.onnx"].includes(home)) return `It uses the operator ${home}.${kind}, and only standard operators are allowed.`;
    if (RANDOM.includes(kind) || kind === "Dropout" && all(node, 1).slice(2).some(name => name.length)) return `Its operator ${kind} draws random numbers, and a file must always give the same answer.`;
    for (const part of all(node, 5).map(fields)) {
      if ([...all(part, 5), ...all(part, 10)].some(outside)) return "Some of its weights are kept outside the file.";
      for (const inner of [...all(part, 6), ...all(part, 11)]) { const why = walk(fields(inner)); if (why) return why; }
    }
  }
}

const outside = tensor => fields(tensor).some(([k, v]) => k === 13 || k === 14 && v);
const all = (list, k) => list.filter(f => f[0] === k).map(f => f[1]);

// All fields of a protobuf message: bytes for the long ones, a number for the short ones.
function fields(b) {
  const out = [];
  let at = 0;
  const number = () => { let n = 0; for (let step = 1, v = 128; v & 128 && step < 2 ** 70; step *= 128) { v = b[at++]; n += (v & 127) * step; } return n; };
  while (at < b.length) {
    const head = number(), field = Math.floor(head / 8);
    if (head % 8 === 0) out.push([field, number()]);
    else if (head % 8 === 2) { const size = number(); out.push([field, b.subarray(at, at += size)]); }
    else if (head % 8 === 1) at += 8;
    else if (head % 8 === 5) at += 4;
    else break;
  }
  return out;
}
