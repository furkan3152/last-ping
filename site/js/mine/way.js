// How far the way to the first file is, from 0 to 1, and how many minutes it still takes at the speed of the last minute and a half.
import { RECIPE, TEAM, WAYS, known, untried } from "./plan.js";

const past = [];

// A file takes ten networks: five that practise, and the same five once more with all nights. With many threads others are learning beside them.
// A way that was chosen later begins with five of its own. The networks of the ways are of different length, so everything is counted in questions that they look at.
export function way({ nets, work, team, chosen = "quick" }, now = Date.now()) {
  const usual = WAYS[chosen].looks ?? RECIPE.looks, size = n => n.size ?? usual;
  const busy = work.filter(Boolean), all = [...nets.map(n => ({ ...n, done: 1 })), ...busy], sum = all.reduce((s, n) => s + n.done * size(n), 0);
  const best = right => all.filter(right).sort((a, b) => b.done - a.done).slice(0, TEAM), full = team?.members.length === TEAM, begins = untried(nets, chosen);
  const needed = [...best(n => n.set === "practice" && (begins ? known(n.way) === chosen : !full || team.members.includes(n.id))), ...best(n => n.set === "all" && !(begins && known(n.way) !== chosen) && (!full || team.members.includes(n.of)))];

  if (past.length && (sum < past.at(-1).sum || sum && !past[0].sum)) past.length = 0;                    // a new start, or the first step: before it the lessons came in
  past.push({ now, sum });
  while (past.length > 2 && now - past[0].now > 90000) past.shift();
  const time = now - past[0].now, speed = (sum - past[0].sum) / time / busy.length;                      // of one thread

  // Every thread takes the next network when it is done with its own.
  const threads = work.map(n => n ? (1 - n.done) * size(n) : 0);
  let end = Math.max(0, ...needed.map(n => (1 - n.done) * size(n)));
  for (let left = 2 * TEAM - needed.length; left > 0 && threads.length; left--) { threads.sort((a, b) => a - b); end = Math.max(end, threads[0] += usual); }
  const there = needed.reduce((s, n) => s + n.done * size(n), 0), whole = needed.reduce((s, n) => s + size(n), 0) + (2 * TEAM - needed.length) * usual;
  return { done: there / whole, minutes: time > 20000 && speed > 0 ? end / speed / 60000 : null };
}
