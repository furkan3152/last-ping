// The pay rule once more, for the browser. The same as `pay` in src/lastping/line.py, with the numbers of src/lastping/config.py.
const FULL_PAY = Math.log(4 / 3), HALF_LIFE_DAYS = 30, PAY_DAYS = 14;

// Only the step below the best earlier file is paid, on the latest 14 nights after the newest champion's lock. And every stretch of
// progress has one clock, which starts on the night when the line first gets there.
export function shares({ line, scores }) {
  const nights = Object.keys(scores).sort(), marks = [], out = {};
  const held = last => {
    const on = line.filter(e => e.base || e.status === "champion" && e.days.at(-1) <= last), stretches = [];
    const newest = Math.max(...on.filter(e => !e.base).map(e => e.locked_at * 1000));
    const window = nights.filter(n => n <= last && Date.parse(n) > newest).slice(-PAY_DAYS);
    const mean = e => window.reduce((s, n) => s + (scores[n][e.key] ?? scores[n][on[0].key])[0], 0) / window.length;
    const ours = Math.min(...on.filter(e => e.base).map(mean));
    let best = ours;
    for (const e of on) if (!e.base && mean(e) < best) { stretches.push([e.key, ours - best, ours - mean(e)]); best = mean(e); }
    return stretches;
  };
  for (const night of nights) {
    const far = Math.max(0, ...held(night).map(([, , to]) => to));
    if (far > (marks.at(-1)?.[0] ?? 0)) marks.push([far, night]);
  }
  for (const [key, low, high] of nights.length ? held(nights.at(-1)) : []) {
    let under = out[key] = 0;
    for (const [lead, night] of marks) {
      const age = (Date.parse(nights.at(-1)) - Date.parse(night)) / 864e5;
      out[key] += Math.max(0, Math.min(high, lead) - Math.max(low, under)) / FULL_PAY * 0.5 ** (age / HALF_LIFE_DAYS);
      under = lead;
    }
  }
  const total = Object.values(out).reduce((s, v) => s + v, 0);
  for (const k in out) out[k] /= Math.max(1, total);
  return out;
}
