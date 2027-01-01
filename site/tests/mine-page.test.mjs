// The page of the miner in a real browser, from the first look to the file in the race. The keys, the transactions, the check of the file and the box are the real
// programs. mine-node.mjs plays the chain, this file plays the box and the faucet, and the training takes no time because the network is one of our free files.
// The miner looks at the chain more often than it really does.
//
//   RECORD=../last-ping-record node --test site/tests/mine-page.test.mjs
//
// Needs Playwright with Chromium. RECORD is a folder or the address of a published record.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import http from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { density } from "../js/area.js";
import { bytes } from "../js/bytes.js";
import { npz } from "../js/numpy.js";
import { NODES } from "../js/chain.js";
import { words as en } from "../js/mine/words.js";
import { Chain } from "./mine-node.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const OURS = "https://furkan3152.github.io/last-ping-record/";                    // the address that stands in the page; here this server gives the record
const site = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), place = process.env.RECORD ?? OURS;
const record = (/^https?:/.test(place) ? place : pathToFileURL(place).href).replace(/\/*$/, "/"), fromRecord = async name => Buffer.from(await bytes(record + name));
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json", ".wasm": "application/wasm", ".svg": "image/svg+xml", ".woff2": "font/woff2" };
const NIGHT = "2026-12-20", KEY = "past-winds-1", BOXES = ["https://box.lastping.org", "https://lastping.pages.dev"], sha256 = data => createHash("sha256").update(data).digest("hex");

// Says what the real engine says after some minutes of work.
const ENGINE = `
  self.onmessage = async ({ data: what }) => {
    if (what.rest) return postMessage({ work: [null] });
    if (!what.start) return;
    const n = what.start.saved.length, answers = new Float32Array(TURNS * 12);
    postMessage({ loading: 0.5, megabytes: 60 });
    postMessage({ open: { rows: 1, nights: 1, nets: n, lessons: "test" } });
    postMessage({ work: [{ id: n + 1, set: "practice", done: 0.5 }] });
    postMessage({ glimpse: { id: n + 1, done: 0.5, mark: -0.08, last: answers } });
    if (n) return;
    postMessage({ net: { id: 1, set: "practice", mark: -0.12, recipe: {}, lessons: "test", last: answers } });
    postMessage({ team: { ahead: -0.16, choice: -0.15, members: [1], last: [answers] } });
    const [body, dense] = await Promise.all(["/made/body", "/made/dense"].map(async at => (await fetch(at)).arrayBuffer()));
    postMessage({ file: { body, ahead: -0.16, nets: "1", lessons: "test", last: { night: "${NIGHT}", dense: new Float32Array(dense) } } });
  };`;
const made = {};
let server, browser, origin;

before(async () => {
  const at = `rehearsal/nights/${NIGHT}`, { line } = JSON.parse(await fromRecord("rehearsal/index.json"));
  const [body, { maps }, ...truth] = await Promise.all([fromRecord(`rehearsal/files/${line.find(e => e.key === KEY).sha256}.onnx`), ...[`maps/${KEY}`, "truth-24", "truth-48", "truth-72"].map(name => npz(`${record}${at}/${name}.npz`))]);
  const [count, , k] = maps.shape, map = (q, h) => Array.from({ length: k }, (_, j) => maps.values.subarray(((q * 3 + h) * k + j) * 6, ((q * 3 + h) * k + j + 1) * 6));
  const dense = Float32Array.from({ length: 30 }, (_, i) => density(map(Math.floor(i / 3), i % 3), ...truth[i % 3].xy.values.subarray(2 * Math.floor(i / 3), 2 * Math.floor(i / 3) + 2)));
  const about = JSON.parse(await fromRecord("training/lessons/index.json"));
  const miner = await readFile(path.join(site, "js/mine/work.js"), "utf8"), quick = miner.replace("every = 12000", "every = 1500");
  assert.notEqual(quick, miner);
  Object.assign(made, {
    "/last-ping/js/mine/work.js": Buffer.from(quick),
    "/last-ping/feedback.html": Buffer.from((await readFile(path.join(site, "feedback.html"), "utf8")).replaceAll(`="${OURS}`, '="/last-ping-record/')),
    "/last-ping/mine.html": Buffer.from((await readFile(path.join(site, "mine.html"), "utf8")).replaceAll(`="${OURS}`, '="/last-ping-record/')),
    "/made/body": body, "/made/dense": Buffer.from(dense.buffer), "/last-ping/js/mine/engine.js": Buffer.from(ENGINE.replace("TURNS", count)),
    "/last-ping-record/training/lessons/index.json": Buffer.from(JSON.stringify({ id: "test", exam: [NIGHT], best: "five-networks-6", record: "rehearsal/", turn: { name: "turn" }, bar: about.bar.slice(-1), yard: about.yard, practice_until: about.practice_until, nights: about.nights })),
    "/last-ping-record/training/lessons/turn": Buffer.from(Float32Array.from({ length: count * 3 }, (_, i) => i % 3 === 0 ? 1 : 0).buffer),
  });
  server = http.createServer(async (q, r) => {
    const url = new URL(q.url, "http://x").pathname, [, top, ...rest] = url.split("/"), type = types[path.extname(url)] ?? (url.startsWith("/made/") || top !== "last-ping" ? "application/octet-stream" : "text/html");
    try { r.writeHead(200, { "content-type": type }).end(made[url] ?? (top === "last-ping" ? await readFile(path.join(site, ...rest)) : await fromRecord(rest.join("/")))); } catch { r.headersSent || r.writeHead(404); r.end(); }
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  origin = `http://127.0.0.1:${server.address().port}`;
  browser = await chromium.launch();
});
after(async () => { await browser.close(); server.close(); });

// One computer with one browser. Several of them can live on the same chain and share the box.
async function computer(world, options = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "en-GB", permissions: ["clipboard-read", "clipboard-write"], ...options }), problems = [];
  context.on("weberror", e => problems.push(e.error().message));
  await context.route(url => url.origin !== origin, async route => {
    const q = route.request(), url = new URL(q.url()), headers = { "access-control-allow-origin": "*", "access-control-allow-headers": "x-hotkey, content-type", "access-control-allow-methods": "PUT" };
    if (NODES.test.some(n => new URL(n).origin === url.origin)) { world.chain.make(); return route.fulfill({ json: world.chain.answer(q.postDataJSON()), headers }); }
    if (!BOXES.includes(url.origin)) { problems.push(q.url()); return route.abort(); }
    if (world.closed?.includes(url.origin)) return route.abort();
    if (q.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const there = world.box.find(f => f.url === q.url());
    if (q.method() !== "PUT") return route.fulfill(there ? { headers, body: there.body } : { status: 404, headers, json: { error: "There is nothing here. This box only keeps the model files of Last Ping miners." } });
    const seal = sha256(`${q.headers()["x-hotkey"]}:${sha256(q.postDataBuffer())}`), lock = Object.values(world.chain.best.state.locks).at(-1);
    assert.equal(url.pathname.split("/").at(-1), `${seal.slice(0, 16)}.onnx`);
    assert.ok(JSON.stringify(lock.info).length, "the lock stands on the chain before the file comes");
    world.box.push({ url: q.url(), body: q.postDataBuffer() });
    return route.fulfill({ status: 201, headers, json: { url: q.url() } });
  });
  return { context, problems, async page(where = "") {
    const page = await context.newPage();
    await page.goto(`${origin}/last-ping/mine.html${where}`);
    await page.waitForFunction(() => !document.querySelector("#go").disabled || !document.querySelector("#now").textContent.startsWith("Loading. If"));
    return page;
  } };
}
const text = (page, id) => page.textContent(`#${id}`);
async function says(page, id, words) {
  const there = page.waitForFunction(([id, words]) => document.getElementById(id).textContent.includes(words), [id, words], { timeout: 25000 });
  await there.catch(async () => assert.fail(`"${words}" does not come. There is "${await text(page, id)}", and the trouble is "${await text(page, "trouble")}".`));
}
const narrow = page => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);

test("one button, some test coins, and the file is in the race", async () => {
  const world = { chain: new Chain(), box: [] }, home = await computer(world), page = await home.page();
  assert.equal(await text(page, "go"), en.go);
  assert.match(await text(page, "now"), /^The first start loads 107 MB/);
  assert.equal(await page.isVisible("#yours"), false);                               // no key is made before somebody wants one
  await says(page, "chart-area", "The dashed line is where our best free file would search");

  await page.click("#go");
  await says(page, "go", en.pause);
  await says(page, "learn", en.learnDone(-0.16, true));                              // the program of the validators has run it
  await says(page, "chart-area", "Blue is where your networks would search");
  await page.waitForSelector("#coins.now-on .address:not([hidden])");
  const address = await text(page, "address");
  assert.match(address, /^5[1-9A-HJ-NP-Za-km-z]{47}$/);
  await page.click("#copy-address");
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), address);
  assert.equal(world.chain.came.length, 0);

  await says(page, "called", en.called(await page.inputValue("#name")));             // before the file goes in, somebody has to say that it can have a name
  await page.click("#rename");
  assert.equal(await page.evaluate(() => document.activeElement.id), "name");
  await page.fill("#name", "Deniz Feneri");
  await page.click("#naming button");
  await says(page, "name-note", en.nameKept(true));
  assert.equal(await page.inputValue("#name"), "deniz-feneri");
  await says(page, "called", en.called("deniz-feneri"));

  await page.reload();                                                               // at work means at work, also on the next visit
  await says(page, "now", en.busy(1));
  await page.click("#go");
  await says(page, "now", en.pausedReady);
  await page.reload();                                                               // and paused means paused
  await says(page, "now", en.again(1));
  assert.deepEqual([await text(page, "address"), await page.inputValue("#name"), await text(page, "go")], [address, "deniz-feneri", en.on]);
  await page.click("#go");
  await says(page, "now", en.busy(1));

  world.closed = BOXES;                                                              // an internet provider that closes the box
  world.chain.best.state.accounts[address] = { nonce: 0, free: 2e9 };                // the faucet
  await says(page, "trouble", "Your internet connection does not open the address where the files are kept.");
  assert.deepEqual([world.chain.came.length, world.box.length], [1, 0]);             // a place in the subnet, and no lock that nobody could follow
  world.closed = BOXES.slice(1);                                                     // one that closes only what lies under pages.dev, as we saw it in Turkey
  await says(page, "enter", "Handed in on");
  assert.equal(await text(page, "trouble"), "");
  await says(page, "now", `${en.rest("quick")} ${en.mayClose}`);                              // the file is in the race, and the computer rests
  assert.deepEqual([await text(page, "go"), await page.isVisible("#called"), await page.isVisible("#tell")], [en.on, false, true]);
  assert.deepEqual([world.chain.came.length, world.box.length], [2, 1]);
  assert.match(world.box[0].url, /^https:\/\/box\.lastping\.org\/f\/deniz-feneri\/[0-9a-f]{16}\.onnx$/);
  assert.ok(world.box[0].body.equals(made["/made/body"]));
  await says(page, "coins", en.coinsDone(1));
  assert.match(await text(page, "sea"), /Its first night begins on .*Five nights are needed/);
  assert.equal(await page.locator("#files-body tr").count(), 1);
  const [saved] = await Promise.all([page.waitForEvent("download"), page.click("#backup-now")]);          // now the key is worth something
  assert.match(await readFile(await saved.path(), "utf8"), new RegExp(`Link with the key: .*#key=.*\nAddress \\(coldkey\\):  ${address}`));
  await page.waitForSelector("#backup-now", { state: "hidden" });
  await page.click("#tell");                                                         // and a word to everybody, beside the lock and not in its place
  assert.equal(await page.isDisabled("#say-send"), true);
  await page.fill("#say-text", "x".repeat(499));
  assert.deepEqual([await text(page, "say-note"), await page.isDisabled("#say-send")], [en.sayRoom(-1), true]);
  await page.fill("#say-text", "Clear guide.\n<b>Slow</b> at night.");
  await page.click("#say-send");
  await says(page, "say-note", "It stands on the chain, in block");
  const spoken = Object.entries(world.chain.best.state.locks).map(([at, { info: [{ value }] }]) => [at.split(" ")[2], (value.value ? Buffer.from(value.value) : Buffer.from(value)).length > 0]);
  assert.deepEqual([world.chain.came.length, world.box.length, spoken.map(v => v[0]).sort(), await page.inputValue("#say-text")], [3, 1, ["1", "2"], ""]);
  const reader = await home.context.newPage();
  await reader.goto(`${origin}/last-ping/feedback.html`);
  await reader.waitForSelector("#said li");
  assert.deepEqual([await reader.textContent("#said blockquote"), await reader.textContent("#said strong"), await reader.locator("#said b").count()], ["Clear guide.\n<b>Slow</b> at night.", `${world.chain.best.state.places && Object.keys(world.chain.best.state.places)[0].split(" ")[1].replace(/^(.{5}).*(.{4})$/, "$1…$2")}`, 0]);
  await reader.waitForFunction(() => document.querySelector("#said p").textContent.endsWith("UTC"));
  assert.match(await reader.textContent("#said p"), /, calls itself deniz-feneri\. Signed in block 8,737,\d+ on .* UTC$/);
  await reader.close();
  assert.match(await text(page, "files-body"), /16\.0% less sea.*Its first night begins on/s);
  assert.ok(await narrow(page));

  const second = await home.page();                                                  // another tab only says where the miner is
  assert.equal(await text(second, "now"), en.elsewhere);
  assert.equal(await second.isDisabled("#go"), true);
  await second.close();

  await page.reload();                                                               // it still rests on the next visit, until somebody wants more
  await says(page, "enter", "Handed in on");
  await says(page, "now", en.rest("quick"));
  await page.click("#go");
  await says(page, "now", en.busy(1));
  await page.click("#go");
  await says(page, "now", en.paused);
  assert.deepEqual([world.chain.came.length, world.box.length], [3, 1]);

  // A phone opens the link of the same miner.
  await page.click("#copy-link");
  const link = await page.evaluate(() => navigator.clipboard.readText()), other = await computer(world, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }), phone = await other.page(link.slice(link.indexOf("#")));
  assert.equal(new URL(phone.url()).hash, "");                                        // the key does not stay in the address bar
  assert.deepEqual([await text(phone, "address"), await phone.inputValue("#name"), await text(phone, "go")], [address, "deniz-feneri", en.go]);
  await says(phone, "coins", en.coinsDone(1));
  assert.match(await text(phone, "now"), /A phone can do it too/);
  assert.ok(await narrow(phone));
  assert.deepEqual([...home.problems, ...other.problems], []);
  await home.context.close(); await other.context.close();
});

test("a page of which a part does not arrive says what to do", async () => {
  for (const [part, id, words] of [["words", "now", "load the page again"], ["work", "trouble", en.broken]]) {
    const home = await computer({ chain: new Chain(), box: [] });
    await home.context.route(`**/js/mine/${part}.js`, route => route.abort());
    const page = await home.context.newPage();
    await page.goto(`${origin}/last-ping/mine.html`);
    await says(page, id, words);
    assert.deepEqual([await page.isDisabled("#go"), await text(page, "go"), /Your computer trains small neural networks/.test(await text(page, "learn"))], [true, en.go, true]);
    await home.context.close();
  }
});

test("a file of one's own is examined here and goes in with the same button and key", async () => {
  const about = JSON.parse(await fromRecord("training/lessons/index.json"));
  const world = { chain: new Chain(), box: [] }, home = await computer(world), page = await home.page(), { write } = await import("../js/mine/file.js");
  const give = body => page.setInputFiles("#own-file", { name: "mine.onnx", mimeType: "application/octet-stream", buffer: Buffer.from(body) }), noted = notes => write(new Uint8Array(made["/made/body"]), { layers: [], members: 0, places: [] }, 0, [], notes);
  await give("no model at all");
  await says(page, "own-text", "This file cannot enter. It is not a model in the format ONNX.");
  await give(made["/made/body"]);                                                    // one of our free files
  await says(page, "own-text", en.ownWeak);
  assert.match(await text(page, "own-text"), /^On 1 night your file needed \d+\.\d% (less|more) sea than our best free file\. This counts only if/);
  assert.equal(await page.isVisible("#own-give"), false);
  assert.equal(await page.evaluate(() => document.getElementById("own-file").files[0]?.name), "mine.onnx");         // the picker goes on saying what was chosen
  const [picker] = await Promise.all([page.waitForEvent("filechooser"), page.click("#own-file")]);
  assert.equal(await page.evaluate(() => document.getElementById("own-file").files.length), 0);                     // so the same file can be chosen once more
  await picker.element().evaluate(box => box.dispatchEvent(new Event("cancel")));
  assert.equal(await page.evaluate(() => document.getElementById("own-file").files[0]?.name), "mine.onnx");
  const live = JSON.parse(await fromRecord("index.json")), nights = Object.keys(live.scores).sort().slice(0, 5), bar = by => JSON.stringify({ ...live, scores: Object.fromEntries(nights.map(n => [n, { ...live.scores[n], [live.best]: [live.scores[n][live.best][0] + by] }])) });
  let now = bar(0);
  await page.route("**/last-ping-record/index.json*", route => route.fulfill({ body: now, contentType: "application/json" }));
  await give(noted({ learned_until: "2026-12-22", practice: "-0.3100" }));             // the notes promise much, and the live nights do not show it
  await says(page, "own-text", en.ownWeak);
  assert.match(await text(page, "own-text"), /newest 5 finished nights of the live race .* so we go by the live nights/);
  assert.equal(await page.isVisible("#own-give"), false);
  now = bar(0.5);                                                                      // as if our free file had been worse, and no note says more
  await give(noted({ learned_until: "2026-12-22" }));
  await says(page, "own-text", en.ownGood);
  assert.ok(await page.isVisible("#own-give"));
  await give(noted({ learned_until: "2099-01-01" }));                                 // has seen all there is, and does not say what it could do before
  await says(page, "own-text", en.ownEasy("2099-01-01", about.practice_until));
  assert.equal(await page.isVisible("#own-give"), false);
  await give(noted({ learned_until: "2099-01-01", practice: "-0.3100" }));
  await says(page, "own-text", en.ownClaim(-0.31, "2099-01-01"));
  assert.ok((await text(page, "own-text")).endsWith(en.ownGood));
  await page.click("#own-give");
  await says(page, "own-text", en.ownGiven);
  await says(page, "learn", en.learnOwn(-0.31));                                     // the training was never started
  await page.waitForSelector("#coins.now-on .address:not([hidden])");
  assert.ok(await narrow(page));
  assert.deepEqual(home.problems, []);
  await home.context.close();
});

test("a link with another miner asks before it takes the place of the one that is here", async () => {
  const world = { chain: new Chain(), box: [] }, home = await computer(world), { newWallet } = await import("../js/mine/wallet.js"), [mine, theirs] = [await newWallet(), await newWallet()];
  let page = await home.page(`#key=${mine.secret}`);
  assert.equal(await text(page, "address"), mine.coldkey);
  for (const [button, address] of [["old", mine.coldkey], ["new", theirs.coldkey]]) {
    const next = await home.context.newPage(), files = [];
    next.on("download", d => files.push(d));
    await next.goto(`${origin}/last-ping/mine.html#key=${theirs.secret}`);           // while the miner of this browser is open in another tab
    await says(next, "now", en.elsewhere);
    await page.close();
    page = next;
    await page.click(`#which button[value=${button}]`);
    await page.waitForFunction(() => !document.querySelector("#go").disabled);
    assert.deepEqual([await text(page, "address"), new URL(page.url()).hash, files.length], [address, "", button === "new" ? 1 : 0]);
    if (files.length) assert.ok((await readFile(await files[0].path(), "utf8")).includes(mine.secret));               // the old one is not lost
  }
  await page.close();
  page = await home.page(`#key=${mine.secret.slice(0, -1)}`);                         // a damaged key is no choice, so nobody is asked
  await says(page, "trouble", "This key is damaged");
  assert.equal(await text(page, "address"), theirs.coldkey);
  assert.deepEqual(home.problems, []);
  await home.context.close();
});
