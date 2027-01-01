// The miner without a face. The page (page.js) and the console (mine/cli.mjs) show what stands in `view` and pass on what the person wants.
//
// It trains networks as long as it is on. As soon as there are test coins it buys a place in the subnet, and as soon as its file is good
// enough it locks that file on the chain and puts it into the box. Then it rests until there are new lessons.
import { bytes } from "../bytes.js";
import { NODE, spawn } from "./thread.js";
import { sha256 } from "./hash.js";
import { notes, write } from "./file.js";
import { DAY, HOUR, deadline, firstNight } from "./nights.js";
import { known, untried } from "./plan.js";

const MINUTE = 6e4;
export const DOOR = 0.05;                        // a first file goes in when it needs so much less sea than our best free one: then five nights are enough to decide
export const STEP = 0.02;                        // the next one has to need 2% less sea than the file that is in the race already, as the rules ask
export const PAUSE = 3 * DAY;                    // between two files. Three can wait at a time, and a decision takes about eight days
const QUIET = 20 * MINUTE;                       // before midnight UTC no new lock: the file has to be in the box when the validators fetch it
const LATE = 15 * MINUTE;                        // a transaction is good for 64 blocks, about 13 minutes. What has not arrived by then never does
const QUIETLY = ["engine", "lessons", "wrong", "room"];                  // troubles that do not come from the chain or the box, so an answer from there does not end them

// What to do with the newest file. `last` is the lock that stands on the chain, whichever computer of this miner wrote it. A second lock on the
// same day would take the place of the first one, but at the end of the line, behind everybody who has come in between. So the first one stays.
export function wish(file, last, now) {
  if (last?.void) last = null;
  if (last && (!file || last.sha === file.sha || 1 + file.ahead > (1 + last.ahead) * (1 - STEP) + 1e-9)) return { do: "race" };
  if (!file) return { do: "learn" };
  if (file.ahead > -DOOR) return { do: "learn", weak: true };
  if (last && now - last.at < PAUSE) return { do: "wait", until: last.at + PAUSE };
  if (now % DAY > DAY - QUIET) return { do: "wait", until: Math.ceil(now / DAY) * DAY };
  return { do: "lock" };
}

export async function openMiner({ store, settings, chain, box, wallet, test, hear, now = Date.now, every = 12000, wait = MINUTE, engine = new URL("engine.js", import.meta.url) }) {
  const { network, netuid, lessons, record } = settings, short = ({ id, set, of, mark, way, looks, recipe, lessons, seed, at }) => ({ id, set, of, mark, way: known(way), size: looks, recipe, lessons, seed, at });
  const view = { on: false, cores: settings.cores, threads: await store.get("threads") ?? settings.threads, name: await store.get("name"), chosen: known(await store.get("way")), loading: null, open: null, work: [], nets: (await store.all("net ")).map(short), glimpses: {}, team: null,
    file: await store.get("file") ?? null, locks: await store.get("locks") ?? [], listed: [], coins: null, need: null, uid: null, chain: null, step: "learn", busy: null, trouble: null };
  let keys = null, making = null, foreman = null, again = null, fails = 0, tending = null, seen = null, further = false, tick = 0, asked = 0, read = 0, ahead = 0;
  let unchecked = null;                                    // a finished file that the program of the validators has not run yet
  let no = null;                                           // what the chain has refused, and until when we do not ask again
  let resting = await store.get("rest") ?? null;           // the lessons after which this miner had nothing more to do
  view.rest = !!resting;
  const chainNow = () => now() + ahead;                    // the nights follow the clock of the chain, and the one of this computer may be wrong

  const tell = change => { Object.assign(view, change); hear(view); };
  const trouble = (where, e) => { console.info(where, e); tell({ trouble: { where, text: e?.message || e?.name || String(e), at: now() } }); };
  const well = () => { if (view.trouble && !QUIETLY.includes(view.trouble.where)) tell({ trouble: null }); };

  // Writes something down for the next visit. A full disk has its own sentence, and it goes away as soon as there is room again.
  async function keep(key, value) {
    try { await store.set(key, value); } catch (e) { throw Object.assign(e, { where: "room" }); }
    if (value !== undefined && view.trouble?.where === "room") tell({ trouble: null });
  }

  const saved = await store.get("secret"), wasOn = !!await store.get("on");              // was it at work when it was closed?
  if (saved) await own(saved);

  async function own(secret) {
    keys = secret ? await wallet.openWallet(secret) : await wallet.newWallet();
    await keep("secret", keys.secret);
    if (!view.name) await rename(`miner-${keys.hotkey.slice(-5).toLowerCase()}`);
    tell({ coldkey: keys.coldkey, hotkey: keys.hotkey });
  }

  // Another miner moves in, before the start. What the old one had on the chain does not belong to it. The networks stay, unless the old one has
  // handed in a file from them: handed in once more by somebody else it would be a copy.
  async function adopt(secret) {
    const old = keys?.secret, used = view.locks.length || view.last, { secret: next } = await wallet.openWallet(secret);              // a damaged key stops here
    if (next === old) return;
    await tending;
    if (old) view.name = null;
    await own(secret);
    if (!old) return;
    seen = no = unchecked = null;
    read = 0;
    await remember([]);
    tell({ coins: null, uid: null, chain: null, last: null, next: null, listed: [], step: "learn", trouble: null });
    if (!used) return;
    for (const k of ["file", "body", "rest", ...view.nets.map(n => `net ${n.id}`)]) await keep(k, undefined);
    resting = null;
    tell({ nets: [], file: null, rest: false });
  }

  async function rename(name) {
    const clean = box.cleanName(name);
    if (!clean) return false;
    await keep("name", clean);
    tell({ name: clean });
    return true;
  }

  // --- training -------------------------------------------------------------------------------------------------

  async function start() {
    if (view.on) return;
    clearTimeout(again);
    further = view.rest;                                                                // the person wants it although there is little left to win
    no = resting = null;
    tell({ on: true, rest: false, trouble: null });
    try {
      await keep("rest", undefined);
      await keep("on", view.on);                                                        // somebody may press pause at any moment
      if (!keys) await (making ??= own());
    } catch (e) { making = null; tell({ on: false }); return trouble("room", e); }
    tend();
    const nets = await store.all("net ");
    if (foreman) return foreman.say({ rest: !view.on });
    const one = foreman = spawn(engine, what => one === foreman && said(what).catch(e => trouble(e.where ?? "engine", e)), e => one === foreman && broken(e));
    tell({ nets: nets.map(short), loading: 0, open: null, team: null, glimpses: {} });
    foreman.say({ start: { lessons, threads: view.threads, saved: nets, limit: settings.limit, recipe: settings.recipe, way: view.chosen } });
    if (!view.on) foreman.say({ rest: true });
  }

  // The training has ended by itself, most of the time because the lessons did not come through. It begins again after a minute, then after two, four and so on.
  function broken(e) {
    const wanted = view.on, where = view.loading === null ? "engine" : "lessons";
    foreman.stop();
    foreman = null;
    tell({ on: false, loading: null, open: null, work: [], glimpses: {} });
    trouble(where, e);
    if (wanted) again = setTimeout(start, wait * Math.min(60, 2 ** fails++));
  }

  async function stop() {
    tell({ on: false });
    foreman?.say({ rest: true });
    await keep("on", view.on);
  }

  // Another way of learning. What was half learned in the old way is lost, and every finished network stays. A computer that rests wakes up, because now there is something to try.
  async function choose(way) {
    if (known(way) === view.chosen) return;
    const go = view.on || view.rest;
    tell({ chosen: known(way), rest: false });
    await keep("way", view.chosen);
    foreman?.stop();
    foreman = null;
    tell({ on: false, loading: null, open: null, work: [], glimpses: {} });
    if (go) await start();
  }

  // Has the chosen way shown what it can do? Then five of its networks have practised, and the best team has learned from all nights.
  const tried = () => !untried(view.nets, view.chosen) && view.team?.members.every(id => view.nets.some(n => n.of === id));

  async function threads(n) {
    foreman?.say({ threads: n });
    tell({ threads: n });
    await keep("threads", n);
  }

  async function said(what) {
    if (what.trouble) return broken(new Error(what.trouble));
    if ("loading" in what) return tell({ loading: what.loading, megabytes: what.megabytes });
    if (what.open) return tell({ open: what.open, loading: null });
    if (what.work) return tell({ work: what.work });
    if (what.team) return tell({ team: what.team });
    if (what.glimpse) return tell({ glimpses: { ...view.glimpses, [what.glimpse.id]: what.glimpse } });
    if (what.drop) { tell({ nets: view.nets.filter(n => n.id !== what.drop) }); return keep(`net ${what.drop}`, undefined); }
    if (what.net) {
      const net = { ...what.net, at: now() };
      const { [net.id]: _, ...glimpses } = view.glimpses;
      fails = 0;
      tell({ nets: [...view.nets, short(net)], glimpses });
      return keep(`net ${net.id}`, net);
    }
    if (what.file) {
      unchecked = { ...what.file, until: 0 };
      await tending;
      tend();
    }
  }

  // Before anybody else sees a file, the same program that the validators use runs it. For that it fetches a past night, and if the network fails it tries again.
  async function check() {
    while (unchecked) {
      const one = unchecked, { body, trial = body, until, why, ...file } = one;
      if (now() < until) throw why;
      try { await test(trial, file.last); } catch (e) {
        Object.assign(one, { until: now() + MINUTE, why: Object.assign(e, { where: e.wrong ? "wrong" : "check" }) });
        if (e.wrong && unchecked === one) unchecked = null;
        throw e;
      }
      if (view.file?.own && file.ahead >= view.file.ahead) { if (unchecked === one) unchecked = null; continue; }          // the person's own file is better
      const done = { ...file, sha: await sha256(new Uint8Array(body)), at: now() };
      await keep("body", body);
      await keep("file", done);
      if (unchecked === one) unchecked = null;
      tell({ file: done, trouble: view.trouble?.where === "wrong" ? null : view.trouble });
    }
  }

  // A file from a program of the person's own. own.js has examined it, and `ahead` is its mark. What the page would do with it is said first, and with `go` it is done.
  // The mark goes into the notes of the file, if it is not there yet, so that another computer of the same miner knows it as well.
  async function give(given, ahead, go = false) {
    if (!(ahead > -1)) throw new Error("A mark lies above -1.");
    const plain = new Uint8Array(given), says = notes(plain), noted = says.practice === ahead.toFixed(4) && says.way ? plain : write(plain, { layers: [], members: 0, places: [] }, 0, [], { practice: ahead.toFixed(4), way: "own" }), body = noted.buffer;
    if (go) await tending;
    const file = { ahead, own: true, way: "own", sha: await sha256(noted), at: now() }, last = view.last ?? view.locks.findLast(l => l.block), plan = wish(file, last, chainNow()), here = view.file;
    if (here && here.ahead < ahead && (last?.void || here.sha !== last?.sha) && !plan.weak && plan.do !== "race") return { do: "keep", ahead: here.ahead };            // a better one waits for its turn already
    if (!go || plan.weak || plan.do === "race") return plan;
    if (!keys) await (making ??= own());
    await keep("body", body);
    await keep("file", file);
    tell({ file });
    tend();
    return plan;
  }

  // A miner that rests goes on by itself when there are new lessons, such as more nights. Asked once an hour, and after every opening of the page.
  async function fresh() {
    if (!resting || now() - asked < HOUR) return;
    const id = await bytes(`${lessons}index.json`).then(b => JSON.parse(new TextDecoder().decode(b)).id, () => null);
    if (!id) return;                                                                    // no connection, the next look is in a minute
    asked = now();
    if (id === resting || !resting) return;
    foreman?.stop();
    foreman = null;
    tell({ rest: false });
    await start();
  }

  // Something that the person wants to tell everybody, signed with the key of this miner. It waits until nothing else is being sent, because the chain takes the transactions of a wallet in their order.
  async function say(text) {
    while (tending) await tending;
    const sent = chain.say({ network, netuid, wallet: keys, text });
    tending = sent.then(() => {}, () => {}).finally(() => { tending = null; });
    const r = await sent;
    Promise.resolve(tending).then(tend);                                              // a file may have become ready meanwhile
    if (!r.ok) throw new Error(r.note);
    return r.block;
  }

  // --- the chain and the box ------------------------------------------------------------------------------------

  // Looks at the chain and does what is possible, one thing after the other. Only one of these runs at a time.
  function tend() {
    tending ??= (async () => {
      const held = await check().then(() => null, e => e);
      for (let k = 0; k < 5 && await round(); k++);
      await listing();
      await fresh();
      if (held) throw held;
    })().then(well, e => e.soon || trouble(e.where ?? (view.busy === "box" ? "box" : "chain"), e)).finally(() => { tending = null; tell({ busy: null }); });
    return tending;
  }

  // What the validators have made of the files, from the public record. They write it every few hours.
  async function listing() {
    if (!record || view.uid === null || now() - read < 10 * MINUTE) return;
    read = now();
    const seen = await bytes(`${record}index.json?${Math.floor(now() / MINUTE / 10)}`).then(b => JSON.parse(new TextDecoder().decode(b))).then(({ line, nights }) => ({ listed: line.filter(e => e.hotkey === keys.hotkey), nights })).catch(() => null);
    if (seen) tell(seen);
  }

  // When the chain has said no, the next try waits, because the reason seldom goes away within a minute.
  async function ask(call) {
    if (no && now() < no.until) throw no.why;
    const r = await call();
    no = r.ok ? null : { until: now() + 5 * MINUTE, why: Object.assign(new Error(r.note ?? ""), { where: "refused" }) };
    if (no) throw no.why;
  }

  // True when something has changed on the chain and it is worth to look again. Pause stops the training only: a finished file goes in all the same.
  async function round() {
    if (!keys) return false;
    const there = await chain.look({ network, netuid, coldkey: keys.coldkey, hotkey: keys.hotkey });
    if (there.now) ahead = there.now - now();
    const outside = there.uid === null, price = async () => { const { register, lock } = await chain.needs({ network, netuid }); view.need = lock + (outside ? register : 0); };
    if (outside) await price();
    tell({ coins: there.free, uid: there.uid, chain: { block: there.block, at: now() } });
    const last = await newest(there.lock);
    tell({ last });
    for (const one of view.locks.filter(l => !l.sent)) {
      if (one.text === last?.text) { if (!last.void) await send(one); continue; }
      if (chainNow() - one.at < LATE) continue;
      await remember(view.locks.filter(l => l !== one));                                // it never came onto the chain, or a newer one stands there: nobody will ask for this file
      if (!view.locks.some(l => l.sha === one.sha)) await keep(`body ${one.sha}`, undefined);
    }
    const next = wish(view.file, last, chainNow()), lock = next.do === "lock";
    if (lock && !outside) await price();                                                // the place may have cost so much that too little is left for the lock
    const few = (lock || outside) && there.free < view.need;
    tell({ step: outside || few ? "coins" : next.do, next });
    if (few) return false;
    if (outside) {
      if (!view.on && !lock && !last) return false;
      await ask(() => { tell({ step: "place", busy: "place" }); return chain.register({ network, netuid, wallet: keys }); });
      return true;
    }
    // From here on more learning would only cost electricity, unless a new way has not shown yet what it can do. A better file that has to wait for its turn needs no learning either.
    const enough = view.open && (tried() || last?.lessons === view.open.lessons && (last.way ?? "quick") === view.chosen);
    if (["race", "wait"].includes(next.do) && enough && view.on && !further && !unchecked) {
      const { lessons } = view.open;
      await stop();
      await keep("rest", resting = lessons);
      tell({ rest: true });
    }
    return lock && enter(last);
  }

  // The lock that stands on the chain. Another computer of the same miner may have written it, then the notes in its file say how good it is.
  async function newest(lock) {
    if (!lock) return null;
    let mine = view.locks.find(l => l.text === lock.text);
    if (!mine) {
      if (seen?.text !== lock.text || seen.void) seen = { text: lock.text, sent: true, ...await other(lock) };
      return { ...seen, at: lock.at, block: lock.block, void: seen.void || listedAs(lock.block) === "void" };
    }
    if (mine.block !== lock.block) {                                                   // seen for the first time. What it has replaced on the same day never takes part
      mine = { ...mine, at: lock.at, block: lock.block };
      await remember([...view.locks.filter(l => l.text !== lock.text && !(l.block && firstNight(l.at) === firstNight(lock.at))), mine]);
    }
    return { ...mine, void: late(mine) };
  }

  const listedAs = block => view.listed.find(e => e.block === block)?.status;

  // A file that no validator could fetch before the questions of its first night came is out for ever, and only a new lock helps. The public record knows it best.
  function late({ at, block, sent, came = at }) {
    const as = listedAs(block);
    return as && as !== "new" ? as === "void" : chainNow() > deadline(at) && !(sent && came < deadline(at));
  }

  async function other({ text, at }) {
    const file = await bytes(text.split(":").slice(2).join(":")).catch(async e => {
      if (e.status === 404 && chainNow() - at > LATE) return null;                     // it never came, so this lock holds nothing back
      if (e.status === 404) throw Object.assign(e, { soon: true });
      if (!e.status) await box.reach();
      throw Object.assign(e, { where: "box" });
    });
    if (!file) return { void: true };
    const body = new Uint8Array(file), { practice, lessons, way } = notes(body);
    if (!practice) throw Object.assign(new Error("not from here"), { where: "other" });
    return { sha: await sha256(body), ahead: Number(practice), lessons, way };
  }

  // Locks the newest file. `last` is what stands on the chain so far, and it does not count, even if it has the same words. The next look finds the new lock and hands the file over.
  async function enter(last) {
    const body = new Uint8Array(await store.get("body")), sha = await sha256(body);
    if (sha !== view.file.sha) return false;                                           // a newer one is on its way into the store
    const seal = await sha256(new TextEncoder().encode(`${keys.hotkey}:${sha}`)), url = box.address({ name: view.name, seal }), text = `lastping1:${seal}:${url}`;
    await box.reach();                                                                  // before anything stands on the chain: a file that nobody can fetch would be void
    await keep(`body ${sha}`, body.buffer);                                       // both are written down first: the lock may come in although this program never hears of it
    await remember([...view.locks.filter(l => l.text !== text), { text, sha, seal, url, name: view.name, ahead: view.file.ahead, way: view.file.way, lessons: view.file.lessons, at: chainNow(), sent: false }]);
    await ask(() => { tell({ busy: "lock" }); return chain.lock({ network, netuid, wallet: keys, text, after: last?.block ?? 0 }); });
    return true;
  }

  async function send(one) {
    const body = await store.get(`body ${one.sha}`);
    tell({ busy: "box" });
    await box.put({ door: await box.reach(), name: one.name, hotkey: keys.hotkey, seal: one.seal, body });
    await keep(`body ${one.sha}`, undefined);
    await remember(view.locks.map(l => l.text === one.text ? { ...l, sent: true, came: chainNow() } : l));
    tell({ last: { ...view.last, sent: true } });
  }

  async function remember(locks) { await keep("locks", locks); tell({ locks }); }

  const clock = setInterval(() => { if (keys && (view.step === "coins" || view.trouble && !QUIETLY.includes(view.trouble.where) || !(++tick % 5))) tend(); }, every);        // every minute is enough, but not for a person who waits
  if (NODE) clock.unref?.();
  return { view, wasOn, start, stop, choose, give, say, threads, rename, tend, adopt, secret: () => keys?.secret, words: () => keys?.words, close: () => { clearInterval(clock); clearTimeout(again); foreman?.stop(); } };
}
