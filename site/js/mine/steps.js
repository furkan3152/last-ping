// The four steps on the way of a miner, and the sentence that stands under each of them. The page and the console show the same ones.
import { NIGHTS, deadline, decided, firstNight } from "./nights.js";
import { words as w } from "./words.js";

const DEAR = 0.1;                                                        // entering takes 0.016 test coins. This much only when many come in at the same time

// `v` is the view of work.js and in `v.way` what way.js says. The state of a step is 0 before it, 1 while it lasts and 2 afterwards.
export function steps(v, now = Date.now()) {
  const good = !!v.file && !v.next?.weak, there = v.uid !== null && v.step !== "coins", enough = v.need && v.coins >= v.need, dear = v.coins > 0 && v.need > DEAR && !enough;          // with a place but without coins for the lock it is not there yet
  const last = v.last ?? v.locks.findLast(l => l.block) ?? null, handed = !!last?.sent && !last.void, wait = v.next?.do === "wait" && v.next.until;
  const entry = handed && v.listed.find(e => e.block === last.block);
  return {
    learn: {
      state: good ? 2 : v.file || v.on ? 1 : 0, bar: v.on && !v.file && v.loading === null ? v.way.done : null,
      text: v.file ? v.file.own ? w.learnOwn(v.file.ahead) : good ? w.learnDone(v.file.ahead, v.on) : w.learnWeak(v.file.ahead) : !v.on ? w.learn0 : v.loading !== null ? w.loading(v.loading) : v.way.minutes === null ? w.learnFirst : w.learnLeft(v.way.minutes),
    },
    coins: {
      state: there ? 2 : v.coldkey ? 1 : 0, ask: !there && !!v.coldkey && !enough && !dear,
      text: there ? w.coinsDone(v.uid) : v.busy === "place" ? w.place : enough ? w.coinsHere(v.coins) : dear ? w.coinsDear(v.coins, v.need) : v.coins > 0 && v.need ? w.coinsFew(v.coins, v.need) : w.coins0,
    },
    enter: {
      state: handed ? 2 : there && good ? 1 : 0,
      text: v.busy === "lock" ? w.enterLock : v.busy === "box" ? w.enterBox : handed ? `${w.enterDone(last.at, last.ahead)}${wait ? ` ${w.enterWait(wait)}` : little(v, last) ? ` ${w.enterLittle(v.file.ahead)}` : ""}` : last?.void ? w.enterAgain
        : last ? w.enterFollow(deadline(last.at)) : wait ? w.enterSoon(wait) : w.enter0,
    },
    sea: { state: handed ? 1 : 0, text: !handed ? w.sea0 : quiet(entry) ? w.seaWait(firstNight(last.at), decided(last.at, v.nights, now), now >= firstNight(last.at)) : `${fate(entry, last.at)}${more(entry, last, decided(last.at, v.nights, now), now)}` },
  };
}

// A newer file is better than the one in the race, but not by as much as the rules ask.
const little = (v, last) => v.next?.do === "race" && v.file && v.file.sha !== last.sha && v.file.ahead < last.ahead - 0.001;

// While a file waits, the person wants to know until when, and after the five nights what a no means.
function more({ status, days: { length: nights }, ratio, asks = 0.02 }, { way = "quick" }, end, now) {
  if (status !== "waiting") return "";
  return nights < NIGHTS ? now < end ? ` ${w.seaDay(end)}` : "" : ratio > 1 - asks ? ` ${w.seaNot(way)}` : "";
}

// What the public record says about a file. Before its first night has been counted there is nothing to say.
const quiet = e => !e || !e.days.length && !["failed", "void"].includes(e.status);
export function fate(e, at, now = Date.now()) {
  if (quiet(e)) return w.states.before(firstNight(at), now >= firstNight(at));
  if (e.status === "champion") return w.states.champion(e.share);
  if (e.status === "void") return w.states.void;
  return e.status === "waiting" ? w.states.waiting(e.days.length, e.ratio, e.asks ?? 0.02) : w.states.failed(e.why || e.note || "");
}
