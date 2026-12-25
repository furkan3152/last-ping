// How far the way to the first file is, from 0 to 1, and how many minutes it still takes at the speed of the last minute and a half.
import { TEAM } from "./plan.js";

const past = [];

export function way({ nets, work }, now = Date.now()) {
  const part = set => Math.min(TEAM, nets.filter(n => n.set === set).length + work.reduce((s, x) => s + (x?.set === set ? x.done : 0), 0)), done = (part("practice") + part("all")) / (2 * TEAM);
  if (past.length && (done < past.at(-1).done || done && !past[0].done)) past.length = 0;              // a new start, or the first step: before it the lessons came in
  past.push({ now, done });
  while (past.length > 2 && now - past[0].now > 90000) past.shift();
  const speed = (done - past[0].done) / (now - past[0].now);
  return { done, minutes: now - past[0].now > 20000 && speed > 0 ? (1 - done) / speed / 60000 : null };
}
