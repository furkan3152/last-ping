// The very file that a miner locked, run on this device. Nothing about the track leaves the page.
let runtime;

async function start() {
  const ort = await import("../vendor/ort.wasm.min.mjs");
  ort.env.wasm.wasmPaths = new URL("../vendor/", import.meta.url).href;
  ort.env.wasm.numThreads = 1;
  ort.env.logLevel = "error";
  return ort;
}

const sessions = new Map();

export async function ask(source, sha, inputs) {
  runtime ??= start();
  const ort = await runtime;
  if (!sessions.has(sha)) {
    const body = await source.file(sha);
    const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", body))].map(b => b.toString(16).padStart(2, "0")).join("");
    if (hash !== sha) throw new Error("The downloaded file does not match its fingerprint.");
    sessions.set(sha, await ort.InferenceSession.create(body, { executionProviders: ["wasm"] }));
  }
  const feed = Object.fromEntries(Object.entries(inputs).map(([k, [v, shape]]) => [k, new ort.Tensor("float32", v, shape)]));
  const session = sessions.get(sha), t = performance.now();
  const { maps } = await session.run(Object.fromEntries(session.inputNames.map(k => [k, feed[k]])));
  const [, horizons, k] = maps.dims, v = Array.from(maps.data);
  return { ms: performance.now() - t, maps: Array.from({ length: horizons }, (_, h) =>
    Array.from({ length: k }, (_, j) => v.slice((h * k + j) * 6, (h * k + j) * 6 + 6)).filter(m => m[0] > 0)) };
}
