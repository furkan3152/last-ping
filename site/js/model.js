// The very file that a miner locked, run on this device. Nothing about the track leaves the page.
import { bytes } from "./bytes.js";

let runtime;

async function start() {
  const at = name => new URL("../vendor/" + name, import.meta.url).href;
  const [ort, packed] = await Promise.all([import("../vendor/ort.wasm.min.mjs"), bytes(at("ort-wasm-simd-threaded.wasm.gz"))]);
  ort.env.wasm.wasmBinary = await unpack(packed);
  ort.env.wasm.wasmPaths = at("");
  ort.env.wasm.numThreads = 1;
  ort.env.logLevel = "error";
  return ort;
}

// 4 MB on the way instead of 15, on any server. Some servers unpack it themselves.
async function unpack(bytes) {
  const [a, b] = new Uint8Array(bytes, 0, 2);
  if (a !== 0x1f || b !== 0x8b) return bytes;
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

const sessions = new Map();

// The published file behind a fingerprint, ready to run. A file that does not fit its fingerprint is refused.
export async function session(source, sha) {
  runtime ??= start().catch(e => { runtime = undefined; throw e; });
  const ort = await runtime;
  if (!sessions.has(sha)) {
    const body = await source.file(sha);
    const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", body))].map(b => b.toString(16).padStart(2, "0")).join("");
    if (hash !== sha) throw new Error("The downloaded file does not match its fingerprint.");
    sessions.set(sha, await ready(ort, body));
  }
  return { ort, model: sessions.get(sha) };
}

// As in sandbox.py: one of the rewrites of ONNX Runtime spoils some sound files, so one that does not open gets a second try with the simple ones only.
async function ready(ort, body) {
  const open = more => ort.InferenceSession.create(body, { executionProviders: ["wasm"], ...more });
  try { return await open(); } catch (first) { return open({ graphOptimizationLevel: "basic" }).catch(() => { throw first; }); }
}

export async function ask(source, sha, inputs) {
  const { ort, model } = await session(source, sha), t = performance.now();
  const { maps } = await model.run(Object.fromEntries(model.inputNames.map(k => [k, new ort.Tensor("float32", ...inputs[k])])));
  const [, horizons, k] = maps.dims, v = Array.from(maps.data);
  return { ms: performance.now() - t, maps: Array.from({ length: horizons }, (_, h) =>
    Array.from({ length: k }, (_, j) => v.slice((h * k + j) * 6, (h * k + j) * 6 + 6)).filter(m => m[0] > 0)) };
}
