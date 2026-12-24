// Who gets in: `decide` of src/lastping/line.py once more, for the browser, with the numbers of src/lastping/config.py.
// Both are asked about the same invented races (site/tests/pay.json). Where they differ, Python is right.
export const MARGIN = 0.02;
const EXAM_DAYS = 5, RACE_NIGHTS = 30, RACE_FILES = 3, TWIN = 0.002, PRESENT = 0.5, LAST_TRUTH = 72 * 3600;
const verdict = (status, days = [], ratio = null, against = null, asks = null) => ({ status, days, ratio, against, asks });
const midnight = night => Date.parse(night) / 1000;

// One verdict per file, worked out night after night as the scores came in. Who is on the line stays there. It takes the index of a record:
// `line` has the files in the order of their locks, `nights` tells which ones still wait for their truth. A file that never arrived gets no verdict.
export function decide({ line, scores, nights = [] }, margin = MARGIN) {
  const days = Object.keys(scores).sort(), starts = days.map(midnight), here = line.filter(e => e.status !== "new" && e.status !== "void");
  const out = new Map(here.filter(e => !e.base).map(e => [e.key, pushedOut(e, line)])), verdicts = new Map(here.map(e => [e.key, verdict(e.base ? "base" : "waiting")]));
  starts.forEach((start, k) => {
    const before = [];
    for (const { key, locked_at } of here) {
      if (verdicts.get(key).status === "waiting") {
        if (locked_at >= start || start + LAST_TRUTH > out.get(key)) continue;
        verdicts.set(key, race(key, before, scores, days.filter((_, i) => i <= k && starts[i] > locked_at), margin));
      }
      if (verdicts.get(key).status !== "failed") before.push([key, verdicts.get(key).status]);
    }
  });
  const late = nights.filter(n => n.valid && !scores[n.night]).map(n => midnight(n.night) + LAST_TRUTH);
  for (const [key, time] of out) {
    const v = verdicts.get(key);
    if (v.status === "waiting" && time < Infinity && !late.some(t => t <= time)) verdicts.set(key, verdict("failed", v.days));
  }
  return verdicts;
}

// The three newest locks of a miner are in the race, whether their files arrive or not. This is the time of the lock that pushes `e` out.
function pushedOut(e, line) {
  return line.slice(line.indexOf(e) + 1).filter(o => o.hotkey === e.hotkey).map(o => o.locked_at).sort((a, b) => a - b)[RACE_FILES - 1] ?? Infinity;
}

// Where a file stands after `days`, the nights since its lock. A night without a valid answer does not count. Five of them in a row, and it is out.
function race(key, before, scores, days, margin) {
  const answered = days.filter(d => key in scores[d]), nights = answered.slice(-RACE_NIGHTS);
  if (days.length >= EXAM_DAYS && !days.slice(-EXAM_DAYS).some(d => key in scores[d])) return verdict("failed", answered);
  if (nights.length < EXAM_DAYS) return verdict("waiting", nights);
  const [missing, gap, against] = bar(key, before, nights.map(d => scores[d]), margin);
  return verdict(missing <= 0 && key in scores[days.at(-1)] ? "champion" : "waiting", nights, Math.exp(gap), against, 1 - Math.exp(gap - missing));
}

// [what is missing, distance, file] for the best file that `key` has to beat and does not. If it beats them all, for the best one. Our own files ask
// for 2%, a file on the line for as much as it brings itself, a file that still waits for 0.2%. Who was silent on most of these nights asks for nothing.
function bar(key, before, nights, margin) {
  const answers = k => nights.filter(s => k in s).length, most = k => answers(k) >= nights.length * PRESENT;
  const gap = (a, b) => {                                             // how far `a` is behind `b`, on the nights that both have answered
    const both = nights.filter(s => a in s && b in s).map(s => s[a][0] - s[b][0]);
    return both.length ? sum(both) / both.length : -Infinity;
  };
  const on = before.filter(([k, status]) => status === "base" ? answers(k) : status === "champion" && most(k)), full = Math.log(1 - margin);
  const asks = i => on[i][1] === "base" ? full : Math.min(0, Math.max(full, ...on.slice(0, i).map(([k]) => gap(on[i][0], k))));
  let best;
  for (const [far, i] of on.map(([k], i) => [gap(key, k), i]).sort((a, b) => b[0] - a[0] || a[1] - b[1])) {
    const missing = far - asks(i);
    best ??= [missing, far, on[i][0]];
    if (missing > 0) return [missing, far, on[i][0]];
  }
  for (const [k, status] of before) {
    const missing = status === "waiting" && most(k) ? gap(key, k) - Math.log(1 - TWIN) : 0;
    if (missing > 0) return [missing, gap(key, k), k];
  }
  return best;
}

// Adds up without a rounding error, like `math.fsum` in Python. A file can make the 2% or miss them by the last digit, and both have to say the same.
function sum(list) {
  const parts = [];
  for (let x of list) {
    let n = 0;
    for (let y of parts) {
      if (Math.abs(x) < Math.abs(y)) [x, y] = [y, x];
      const high = x + y, low = y - (high - x);
      if (low) parts[n++] = low;
      x = high;
    }
    parts.splice(n, Infinity, x);
  }
  let total = parts.pop() ?? 0, low = 0;
  while (parts.length && !low) {
    const x = total, y = parts.pop();
    total = x + y;
    low = y - (total - x);
  }
  const up = total + 2 * low;                                         // half way between two numbers the next part decides
  return low * (parts.at(-1) ?? 0) > 0 && up - total === 2 * low ? up : total;
}
