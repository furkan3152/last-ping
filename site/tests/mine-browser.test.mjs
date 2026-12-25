// The keys and the two transactions of a miner in a real browser, once in a page and once in a module worker. mine-node.mjs plays the chain, and nothing goes out.
//
//   node --test site/tests/mine-browser.test.mjs
//
// Needs Playwright with Chromium.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Chain } from "./mine-node.mjs";
import { NODES } from "../js/chain.js";

const { chromium } = createRequire(import.meta.url)("playwright");
const site = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), types = { ".js": "text/javascript", ".mjs": "text/javascript" };
const TEXT = `lastping1:${"5e".repeat(32)}:https://box.example.org/f/my-name/5e5e5e5e5e5e5e5e.onnx`;
// What a miner does, from the first key to the lock. The page and the worker run the very same lines.
const WORK = `
  import { addressOk, newWallet, openWallet } from "/js/mine/wallet.js";
  import { lock, look, register } from "/js/mine/send.js";
  export async function work(told, given) {
    const wallet = await newWallet(), { coldkey, hotkey, secret, words } = wallet, where = { network: "test", netuid: 775 }, states = [], onState = s => states.push(s);
    const good = JSON.stringify(await openWallet(secret)) === JSON.stringify(wallet) && addressOk(coldkey) && addressOk(hotkey);
    const before = await look({ ...where, coldkey, hotkey });
    await told(coldkey);
    const place = await register({ ...where, wallet, onState }), locked = await lock({ ...where, wallet, text: given, onState });
    return { good, words: words.hotkey.split(" ").length, before, place, locked, states, after: await look({ ...where, coldkey, hotkey }) };
  }`;
const made = {
  "/": ["text/html", "<!doctype html><meta charset=utf-8><title>A miner</title>"],
  "/work.js": ["text/javascript", WORK],
  "/worker.js": ["text/javascript", `import { work } from "/work.js";
    const next = () => new Promise(done => addEventListener("message", e => done(e.data), { once: true }));
    const given = await next();
    try { postMessage({ end: await work(async coldkey => { postMessage({ coldkey }); await next(); }, given) }); } catch (e) { postMessage({ failed: e.stack }); }`],
};
let server, browser, address;

before(async () => {
  server = http.createServer(async (q, r) => {
    const { pathname } = new URL(q.url, "http://x"), file = path.join(site, pathname);
    try {
      const [type, body] = made[pathname] ?? [types[path.extname(file)], file.startsWith(site) && await readFile(file)];
      r.writeHead(200, { "content-type": type }).end(body);
    } catch { r.writeHead(404).end(); }
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  address = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
after(async () => { await browser.close(); server.close(); });

async function mine(run) {
  const context = await browser.newContext(), page = await context.newPage(), chain = new Chain(), problems = [];
  page.on("pageerror", e => problems.push(e.message));
  page.on("console", m => m.type() === "error" && problems.push(m.text()));
  await context.route(url => url.origin !== new URL(address).origin, route => {
    if (!NODES.test.includes(new URL(route.request().url()).origin)) return problems.push(route.request().url()) && route.abort();
    // The clock of a browser runs as it does. So this chain makes its blocks faster than the real one, one for every question.
    chain.make();
    return route.fulfill({ json: chain.answer(route.request().postDataJSON()), headers: { "access-control-allow-origin": "*" } });
  });
  await context.exposeFunction("fund", coldkey => { chain.best.state.accounts[coldkey] = { nonce: 0, free: 1e9 }; });
  await page.goto(address);
  const seen = await page.evaluate(run, TEXT);
  await context.close();
  assert.deepEqual(problems, []);
  return { chain, seen };
}

function check({ chain, seen }) {
  assert.deepEqual([seen.good, seen.words, seen.before.free, seen.before.uid, seen.before.lock], [true, 12, 0, null, null]);
  assert.deepEqual([seen.place.ok, seen.locked.ok], [true, true], JSON.stringify([seen.place, seen.locked]));
  assert.deepEqual(seen.states, ["sending", "waiting", "done", "sending", "waiting", "done"]);
  assert.deepEqual([seen.after.uid, seen.after.lock.text, seen.after.lock.block], [1, TEXT, seen.locked.block]);
  assert.equal(chain.came.length, 2);                                   // the chain has checked both signatures
}

test("in a page", async () => check(await mine(async text => (await import("/work.js")).work(window.fund, text))));

test("in a module worker", async () => check(await mine(text => new Promise((done, failed) => {
  const worker = new Worker("/worker.js", { type: "module" });
  worker.onerror = e => failed(new Error(e.message));
  worker.onmessage = async ({ data }) => {
    if (data.coldkey) { await window.fund(data.coldkey); worker.postMessage("go on"); }
    else if (data.failed) failed(new Error(data.failed));
    else done(data.end);
  };
  worker.postMessage(text);
}))));
