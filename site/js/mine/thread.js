// The same few words for threads in a browser and under Node, where the console of the miner runs.
export const NODE = typeof process === "object" && !!process.versions?.node && typeof window === "undefined" && typeof WorkerGlobalScope === "undefined";

const threads = NODE ? await import("node:worker_threads") : null;

// A new thread that runs the module at `url`. `hear` gets what it says, `fail` gets the reason if it breaks.
export function spawn(url, hear, fail) {
  if (NODE) {
    const w = new threads.Worker(url);
    w.on("message", hear).on("error", fail);
    return { say: (what, give = []) => w.postMessage(what, give), stop: () => w.terminate() };
  }
  const w = new Worker(url, { type: "module" });
  w.onmessage = e => hear(e.data);
  w.onerror = e => fail(new Error(e.message || "A part of the program could not be loaded."));
  return { say: (what, give = []) => w.postMessage(what, give), stop: () => w.terminate() };
}

// Inside a thread: hear the one that started it. The answer is the way to speak to it.
export function inside(hear) {
  if (NODE) {
    threads.parentPort.on("message", hear);
    return (what, give = []) => threads.parentPort.postMessage(what, give);
  }
  self.onmessage = e => hear(e.data);
  return (what, give = []) => self.postMessage(what, give);
}
