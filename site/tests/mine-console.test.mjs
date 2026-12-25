// The miner in a console, mine/cli.mjs, as a person starts it: for the first time, once more, on a second computer, and with a wrong key.
// The chain is the one from mine-node.mjs, in the memory of the program itself. There are no lessons here, so nothing is trained.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { WORDS } from "../js/mine/words.js";
import { picture } from "../../mine/picture.mjs";

const PROGRAM = fileURLToPath(new URL("../../mine/cli.mjs", import.meta.url)), CHAIN = `data:text/javascript,${encodeURIComponent(`import { Chain } from "${new URL("./mine-node.mjs", import.meta.url)}"; new Chain().serve();`)}`;
const folder = mkdtempSync(join(tmpdir(), "console-")), begun = [];
test.after(async () => { begun.forEach(p => p.kill("SIGKILL")); await new Promise(r => setTimeout(r, 100)); rmSync(folder, { recursive: true }); });

function start(home, ...options) {
  const p = spawn(process.execPath, ["--import", CHAIN, PROGRAM, "--home", join(folder, home), "--lessons", folder, "--lang", "en", ...options], { stdio: ["ignore", "pipe", "pipe"] });
  begun.push(p);
  p.said = "";
  for (const s of [p.stdout, p.stderr]) s.on("data", d => { p.said += d; });
  p.end = new Promise(done => p.on("close", done));
  return p;
}
const until = async (what, p) => { for (let i = 0; i < 500; i++) { if (what()) return; await new Promise(r => setTimeout(r, 20)); } assert.fail(`${what}\n${p.said}`); };
const file = (home, name) => join(folder, home, name), view = home => JSON.parse(readFileSync(file(home, "view.json"), "utf8")), key = home => readFileSync(file(home, "key.txt"), "utf8").trim();

test("a miner that is stopped and started again is the same one", { skip: process.platform === "win32" }, async () => {
  let p = start("a", "--name", "Deniz Feneri");
  await until(() => existsSync(file("a", "key.txt")) && /Get test coins: It needs about/.test(p.said), p);
  const { coldkey, name, on } = view("a"), secret = key("a");
  assert.deepEqual([name, on, statSync(file("a", "key.txt")).mode & 0o777], ["deniz-feneri", true, 0o600]);
  assert.ok(p.said.includes(coldkey) && !p.said.includes(secret), p.said);

  const looks = start("a");                                                          // a second start shows the first one and does not disturb it
  await until(() => looks.said.includes(coldkey), looks);
  p.kill("SIGHUP");                                                                  // the window is closed, and the miner goes on
  await new Promise(r => setTimeout(r, 300));
  assert.equal(p.exitCode, null);
  const stop = start("a", "--stop");
  await stop.end;
  assert.match(stop.said, /The miner has stopped/);
  assert.deepEqual([await p.end, await looks.end, existsSync(file("a", "pid"))], [0, 0, false]);

  writeFileSync(file("a", "pid"), String(process.pid));                              // after a restart of the computer another program has the old number
  p = start("a");
  await until(() => /Get test coins/.test(p.said) && view("a").on, p);
  assert.deepEqual([view("a").coldkey, view("a").name, key("a")], [coldkey, "deniz-feneri", secret]);

  const other = start("b", secret, "--name", "deniz-feneri");                        // a second computer with the same key
  await until(() => existsSync(file("b", "key.txt")), other);
  assert.equal(view("b").coldkey, coldkey);
  const third = start("c");
  await until(() => existsSync(file("c", "key.txt")), third);
  third.kill("SIGTERM");
  await third.end;
  const taken = start("c", secret);
  assert.equal(await taken.end, 1);
  assert.match(taken.said, /^This computer already has another miner in .*--home FOLDER\.$/m);
  const damaged = start("d", secret.slice(1));
  assert.equal(await damaged.end, 1);
  assert.match(damaged.said, /^This key is damaged/m);
});

test("the picture shows every step in both languages, within the width of the window", () => {
  const net = (id, mark, set = "practice") => ({ id, mark, set }), NOON = Date.parse("2026-12-26T12:00:00Z");
  const begin = { on: true, name: "deniz-feneri", coldkey: "5C".padEnd(48, "x"), loading: 0.4, nets: [], work: [], glimpses: {}, team: null, file: null, locks: [], coins: 0, need: 0.016, uid: null, busy: null, trouble: null, rest: false, way: { done: 0, minutes: null } };
  const life = [{ ...begin, on: false, coldkey: undefined, hotkey: undefined, loading: null, need: null, coins: null, way: { done: 0, minutes: null } }, begin, { ...begin, loading: null, nets: [net(1, -0.1)], glimpses: { 2: { id: 2, mark: 0.3 } }, way: { done: 0.3, minutes: 12 } }, { ...begin, loading: null, coins: 2, busy: "place", way: { done: 1, minutes: 1 } },
    { ...begin, loading: null, way: null, uid: 7, busy: "box", file: { ahead: -0.17 }, team: { ahead: -0.17 }, nets: [net(1, -0.1), net(2, -0.12), net(3, 0, "all")], locks: [{ at: NOON, ahead: -0.17, sent: false }] },
    { ...begin, loading: null, way: null, on: false, rest: true, uid: 7, file: { ahead: -0.17 }, team: { ahead: -0.17 }, nets: [net(1, -0.1)], locks: [{ at: NOON, ahead: -0.17, sent: true }], trouble: { where: "chain", text: "why" } }];
  for (const [lang, w] of Object.entries(WORDS)) for (const isTTY of [true, false]) {
    let all = "";
    const out = { isTTY, columns: 72, on() {}, write: t => { all += t; } }, screen = picture(out, w, { key: "/home/me/.last-ping/key.txt", page: "https://example.org/mine.html" });
    for (const v of life) screen.show(v);
    screen.end();
    const plain = all.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "");
    assert.doesNotMatch(plain, /undefined|NaN|null|\[object|=>/, lang);
    for (const words of [w.learn, w.coins, w.enter, w.sea, w.place, w.enterBox, w.trouble.chain]) assert.ok(plain.replace(/\s+/g, " ").includes(words), `${lang}: ${words}`);
    if (isTTY) for (const line of plain.split("\n")) assert.ok(line.replace(/\r/g, "").length <= 72, `${lang}: ${line}`);
  }
  for (const w of Object.values(WORDS)) for (const v of life) for (const rows of [24, 30, 50]) {          // the usual window of a remote console has 24 lines: what matters stays in it
    let all = "";
    picture({ isTTY: true, columns: 80, rows, on() {}, write: t => { all += t; } }, w, { key: "/home/me/.last-ping/key.txt", page: "https://example.org/mine.html" }).show(v);
    const plain = all.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "");
    assert.ok(plain.split("\n").length <= rows, `${plain.split("\n").length} lines in ${rows}`);
    assert.doesNotMatch(plain, /undefined/);
    for (const words of [w.learn, w.coins, w.enter, w.sea, ...v.coldkey && v.uid === null && !(v.coins >= v.need) ? [v.coldkey] : []]) assert.ok(plain.includes(words), `${rows}: ${words}`);
  }
  for (const columns of [undefined, 0, 1, 12, 41, 300]) {                                          // some consoles on the web say 0 at first
    const screen = picture({ isTTY: true, columns, on() {}, write() {} }, WORDS.en, { key: "/home/me/.last-ping/key.txt", page: "https://example.org/mine.html" });
    for (const v of life) screen.show(v);
  }
});
