// How far the way to the first file is, from 0 to 1, and how many minutes it still takes at the speed of the last minute and a half.
import { TEAM } from "./plan.js";

const past = [];

// A file takes ten networks: five that practise, and the same five once more with all nights. With many threads others are learning beside them.
export function way({ nets, work, team }, now = Date.now()) {
  const busy = work.filter(Boolean), all = [...nets.map(n => ({ ...n, done: 1 })), ...busy], sum = all.reduce((s, n) => s + n.done, 0);
  const best = right => all.filter(right).map(n => n.done).sort((a, b) => b - a).slice(0, TEAM), full = team?.members.length === TEAM;
  const needed = [...best(n => n.set === "practice"), ...best(n => n.set === "all" && (!full || team.members.includes(n.of)))];

  if (past.length && (sum < past.at(-1).sum || sum && !past[0].sum)) past.length = 0;                    // a new start, or the first step: before it the lessons came in
  past.push({ now, sum });
  while (past.length > 2 && now - past[0].now > 90000) past.shift();
  const time = now - past[0].now, speed = (sum - past[0].sum) / time / busy.length;                      // of one thread, in networks

  // Every thread takes the next network when it is done with its own.
  const threads = work.map(n => n ? 1 - n.done : 0);
  let end = Math.max(0, ...needed.map(done => 1 - done));
  for (let left = 2 * TEAM - needed.length; left > 0 && threads.length; left--) { threads.sort((a, b) => a - b); end = Math.max(end, ++threads[0]); }
  return { done: needed.reduce((s, done) => s + done, 0) / (2 * TEAM), minutes: time > 20000 && speed > 0 ? end / speed / 60000 : null };
}
