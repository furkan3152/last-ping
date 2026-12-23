// A map is up to five ellipses: [weight, east km, north km, size 1, size 2, angle]. The same rules as src/lastping/score.py.
const NU = 4, MIN_KM = 1;

export function density(map, x, y) {
  let p = 0;
  for (const [w, e, n, a, b, t] of map) {
    if (!(w > 0)) continue;
    const s1 = Math.max(a, MIN_KM), s2 = Math.max(b, MIN_KM), c = Math.cos(t), s = Math.sin(t);
    const dx = x - e, dy = y - n;
    const r2 = ((dx * c + dy * s) / s1) ** 2 + ((dy * c - dx * s) / s2) ** 2;
    p += w / (2 * Math.PI * s1 * s2) * (1 + r2 / NU) ** -(NU / 2 + 1);
  }
  return p;
}

export const answered = map => map.some(m => m[0] > 0);

export function middle(map) {
  let e = 0, n = 0, w = 0;
  for (const m of map) { e += m[0] * m[1]; n += m[0] * m[2]; w += m[0]; }
  return [e / w, n / w];
}

// Probability on a square grid around the map, with the density that encloses each share of it.
export function field(map, shares = [0.25, 0.5, 0.75, 0.9], size = 180) {
  const [e, n] = middle(map);
  const half = 7 * Math.max(...map.filter(m => m[0] > 0).map(m => Math.hypot(m[1] - e, m[2] - n) / 5 + Math.max(m[3], m[4], MIN_KM)));
  const cell = 2 * half / size, values = new Float64Array(size * size);
  for (let j = 0, k = 0; j < size; j++) {
    for (let i = 0; i < size; i++, k++) values[k] = density(map, e - half + (i + 0.5) * cell, n + half - (j + 0.5) * cell);
  }
  const order = Float64Array.from(values).sort().reverse();
  const levels = [], areas = [];
  let sum = 0, k = 0;
  for (const share of shares) {
    while (k < order.length && sum < share) sum += order[k++] * cell * cell;
    levels.push(order[Math.max(0, k - 1)]);
    areas.push(k * cell * cell);
  }
  return { values, size, cell, west: e - half, north: n + half, shares, levels, areas };
}

// Search the most likely water first: how much is searched when the object is found at (x, y)?
export function swept(f, map, x, y) {
  const p = density(map, x, y);
  let cells = 0;
  for (const v of f.values) cells += v >= p;
  return cells * f.cell * f.cell;
}

// The map between two answered hours, or between the last ping and the first one.
export function between(maps, hours, h) {
  let k = 0;
  while (k < hours.length - 1 && h > hours[k]) k++;
  const to = maps[k];
  const [t0, from] = k === 0 ? [0, to.map(m => [m[0], 0, 0, 0.3, 0.3, m[5]])] : [hours[k - 1], maps[k - 1]];
  const f = Math.max(0, Math.min(1, (h - t0) / (hours[k] - t0)));
  return to.map((m, i) => m.map((v, c) => (c === 0 || c === 5 ? v : from[i][c] + (v - from[i][c]) * f)));
}

export const km2 = v => v >= 9950 ? `${(v / 1000).toFixed(0)},000` : v >= 1000 ? `${Math.floor(v / 1000)},${String(Math.round(v / 10) * 10 % 1000).padStart(3, "0")}`
  : v >= 100 ? `${Math.round(v / 5) * 5}` : `${Math.round(v)}`;
