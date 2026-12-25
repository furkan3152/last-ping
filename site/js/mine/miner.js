// The miner without a face. The page (page.js) and the console (mine/cli.mjs) show what stands in `view` and pass on what the person wants.
//
// It trains networks as long as it is on. As soon as there are test coins it buys a place in the subnet, and as soon as its file is good
// enough it locks that file on the chain and puts it into the box. Later a better file takes the place of the old one.
import { bytes } from "../bytes.js";
import { NODE, spawn } from "./thread.js";
import { sha256 } from "./hash.js";
import { notes } from "./file.js";

const MINUTE = 6e4, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
export const DOOR = 0.05;                        // a first file goes in when it needs so much less sea than our best free one: then five nights are enough to decide
export const BETTER = 0.003;                     // on the day of the lock, so much less sea makes a new file worth it: only the last lock before midnight UTC counts
export const STEP = 0.02;                        // after that, the rules ask for 2% less sea than the file that is in the race already
export const PAUSE = 3 * DAY;                    // between two files on different days. Three can wait at a time, and a decision takes about eight days
const QUIET = 20 * MINUTE;                       // before midnight UTC no new lock: the file has to be in the box when the validators fetch it

// What to do with the newest file. `last` is the lock that stands on the chain, whichever computer of this miner wrote it.
export function wish(file, last, now) {
  if (last?.void) last = null;
  const today = last && Math.floor(last.at / DAY) === Math.floor(now / DAY);
  if (last && (!file || last.sha === file.sha || file.ahead > last.ahead - (today ? BETTER : STEP))) return { do: "race", fixed: !today };
  if (!file) return { do: "learn" };
  if (file.ahead > -DOOR) return { do: "learn", weak: true };
  if (now % DAY > DAY - QUIET) return { do: "wait", until: Math.ceil(now / DAY) * DAY };
  if (last && !today && now - last.at < PAUSE) return { do: "wait", until: last.at + PAUSE };
  return { do: "lock" };
}

// The first midnight UTC after a lock starts its first night. A night is decided three days and seven hours later, and five are needed.
export const firstNight = at => Math.ceil(at / DAY) * DAY;
export const decided = at => firstNight(at) + 4 * DAY + 78 * HOUR;

export async function openMiner({ store, settings, chain, box, wallet, test, hear, now = Date.now, every = 12000, engine = new URL("engine.js", import.meta.url) }) {
  const { network, netuid, lessons } = settings, short = ({ id, set, of, mark, recipe, seed, at }) => ({ id, set, of, mark, recipe, seed, at });
  const view = { on: false, cores: settings.cores, threads: await store.get("threads") ?? settings.threads, name: await store.get("name"), loading: null, open: null, work: [], nets: (await store.all("net ")).map(short), glimpses: {}, team: null,
    file: await store.get("file") ?? null, locks: await store.get("locks") ?? [], coins: null, need: null, uid: null, chain: null, step: "learn", busy: null, trouble: null, rest: false };
  let keys = null, foreman = null, tending = null, seen = null, further = false, tick = 0, asked = 0;

  const tell = change => { Object.assign(view, change); hear(view); };
  const trouble = (where, e) => { console.info(where, e); tell({ trouble: { where, text: String(e?.message ?? e), at: now() } }); };
  const well = () => { if (view.trouble && view.trouble.where !== "engine") tell({ trouble: null }); };

  const saved = await store.get("secret"), wasOn = !!await store.get("on");              // was it at work when it was closed?
  if (saved) await own(saved);

  async function own(secret) {
    keys = secret ? await wallet.openWallet(secret) : await wallet.newWallet();
    await store.set("secret", keys.secret);
    if (!view.name) await rename(`miner-${keys.hotkey.slice(-5).toLowerCase()}`);
    tell({ coldkey: keys.coldkey, hotkey: keys.hotkey });
  }

  async function rename(name) {
    const clean = box.cleanName(name);
    if (!clean) return false;
    await store.set("name", clean);
    tell({ name: clean });
    return true;
  }

  // --- training -------------------------------------------------------------------------------------------------

  async function start() {
    if (view.on) return;
    further = view.rest;                                                                // the person wants it although there is little left to win
    tell({ on: true, rest: false, trouble: null });
    await store.set("on", true);
    if (!keys) await own();
    tend();
    if (foreman) return foreman.say({ rest: false });
    foreman = spawn(engine, what => said(what).catch(e => trouble("engine", e)), e => { foreman = null; tell({ on: false }); trouble("engine", e); });
    const nets = await store.all("net ");
    tell({ nets: nets.map(short), loading: 0, open: null, team: null, glimpses: {} });
    foreman.say({ start: { lessons, threads: view.threads, saved: nets, limit: settings.limit, recipe: settings.recipe } });
  }

  async function stop() {
    await store.set("on", false);
    foreman?.say({ rest: true });
    tell({ on: false });
  }

  async function threads(n) {
    await store.set("threads", n);
    foreman?.say({ threads: n });
    tell({ threads: n });
  }

  async function said(what) {
    if (what.trouble) return trouble("engine", new Error(what.trouble));
    if ("loading" in what) return tell({ loading: what.loading, megabytes: what.megabytes });
    if (what.open) return tell({ open: what.open, loading: null });
    if (what.work) return tell({ work: what.work });
    if (what.team) return tell({ team: what.team });
    if (what.glimpse) return tell({ glimpses: { ...view.glimpses, [what.glimpse.id]: what.glimpse } });
    if (what.drop) { tell({ nets: view.nets.filter(n => n.id !== what.drop) }); return store.set(`net ${what.drop}`, undefined); }
    if (what.net) {
      const net = { ...what.net, at: now() };
      const { [net.id]: _, ...glimpses } = view.glimpses;
      tell({ nets: [...view.nets, short(net)], glimpses });
      return store.set(`net ${net.id}`, net);
    }
    if (what.file) {
      const { body, ...file } = what.file, sha = await sha256(new Uint8Array(body));
      await test(body, file.last);                                                     // run by the same program that the validators use, before anybody else sees it
      await store.set("body", body);
      await store.set("file", { ...file, sha, at: now() });
      tell({ file: { ...file, sha, at: now() } });
      tend();
    }
  }

  // A miner that rests goes on by itself when there are new lessons, such as more nights. Asked once an hour.
  async function fresh() {
    if (!view.rest || !view.open || now() - asked < HOUR) return;
    asked = now();
    const { id } = JSON.parse(new TextDecoder().decode(await bytes(`${lessons}index.json`)));
    if (id === view.open.lessons || !view.rest) return;
    foreman?.stop();
    foreman = null;
    tell({ rest: false });
    await start();
  }

  // --- the chain and the box ------------------------------------------------------------------------------------

  // Looks at the chain and does what is possible, one thing after the other. Only one of these runs at a time.
  function tend() {
    tending ??= (async () => { for (let k = 0; k < 5 && await round(); k++); await fresh(); })()
      .then(well, e => trouble(e.where ?? (view.busy === "box" ? "box" : "chain"), e)).finally(() => { tending = null; tell({ busy: null }); });
    return tending;
  }

  // True when something has changed on the chain and it is worth to look again.
  async function round() {
    if (!keys) return false;
    const there = await chain.look({ network, netuid, coldkey: keys.coldkey, hotkey: keys.hotkey });
    if (there.uid === null) { const { register, lock } = await chain.needs({ network, netuid }); view.need = register + lock; }
    tell({ coins: there.free, uid: there.uid, chain: { block: there.block, at: now() } });
    const last = await newest(there.lock), unsent = view.locks.find(l => !l.sent);
    if (unsent) await send(unsent, there.lock);
    const next = wish(view.file, last, now());
    if (there.uid === null) {
      tell({ step: "coins", next });
      if (!view.on || there.free < view.need) return false;
      tell({ step: "place", busy: "place" });
      const r = await chain.register({ network, netuid, wallet: keys });
      if (!r.ok) throw new Error(r.note ?? "The chain did not take the registration.");
      return true;
    }
    tell({ step: next.do, next, last });
    if (next.fixed && view.on && !further && view.open?.lessons === last.lessons) { await stop(); tell({ rest: true }); }       // more learning would only cost electricity
    return next.do === "lock" && view.on && enter();
  }

  // The lock that stands on the chain. Another computer of the same miner may have written it, then the notes in its file say how good it is.
  async function newest(lock) {
    if (!lock) return null;
    let mine = view.locks.find(l => l.text === lock.text);
    if (!mine) {
      const begun = await store.get("begun");                                          // the page was closed before the chain had answered
      if (begun?.text === lock.text) await remember([...view.locks, mine = { ...begun, block: lock.block }]);
    }
    if (mine) return { ...mine, at: lock.at, block: lock.block };
    if (seen?.text !== lock.text || seen.void) seen = { text: lock.text, at: lock.at, block: lock.block, sent: true, ...await other(lock) };
    return seen;
  }

  async function other({ text, at }) {
    const file = await bytes(text.split(":").slice(2).join(":")).catch(async e => {
      if (e.status === 404 && now() - at > HOUR) return null;                          // it never came, so this lock holds nothing back
      if (!e.status) await box.reach();
      throw Object.assign(e, { where: "box" });
    });
    if (!file) return { void: true };
    const body = new Uint8Array(file), { practice, lessons } = notes(body);
    if (!practice) throw Object.assign(new Error("not from here"), { where: "other" });
    return { sha: await sha256(body), ahead: Number(practice), lessons };
  }

  async function enter() {
    const body = new Uint8Array(await store.get("body")), sha = await sha256(body);
    if (sha !== view.file.sha) return false;                                           // a newer one is on its way into the store
    const seal = await sha256(new TextEncoder().encode(`${keys.hotkey}:${sha}`)), url = box.address({ name: view.name, seal }), text = `lastping1:${seal}:${url}`;
    const one = { text, sha, seal, url, name: view.name, ahead: view.file.ahead, lessons: view.file.lessons, at: now(), sent: false };
    await box.reach();                                                                  // before anything stands on the chain: a file that nobody can fetch would be void
    await store.set(`body ${sha}`, body.buffer);                                       // first here, so that the file is never lost between the lock and the box
    await store.set("begun", one);
    tell({ busy: "lock" });
    const r = await chain.lock({ network, netuid, wallet: keys, text });
    if (!r.ok) throw new Error(r.note ?? "The chain did not take the lock.");
    await remember([...view.locks, { ...one, block: r.block }]);
    await send(view.locks.at(-1), { text });
    return true;
  }

  async function send(one, lock) {
    if (lock && lock.text !== one.text) return remember(view.locks.filter(l => l !== one));      // a newer lock stands on the chain, nobody will ask for this file
    const body = await store.get(`body ${one.sha}`);
    tell({ busy: "box" });
    await box.put({ door: await box.reach(), name: one.name, hotkey: keys.hotkey, seal: one.seal, body });
    await store.set(`body ${one.sha}`, undefined);
    await remember(view.locks.map(l => l.text === one.text ? { ...l, sent: true } : l));
  }

  async function remember(locks) { await store.set("locks", locks); tell({ locks }); }

  const clock = setInterval(() => { if (keys && (view.step === "coins" || view.trouble || !(++tick % 5))) tend(); }, every);        // every minute is enough, but not for a person who waits
  if (NODE) clock.unref?.();
  return { view, wasOn, start, stop, threads, rename, tend, adopt: own, secret: () => keys?.secret, words: () => keys?.words, close: () => { clearInterval(clock); foreman?.stop(); } };
}
