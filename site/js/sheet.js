// The contact sheet of one night: 49 of its questions, each with the map that the file drew and the place where the buoy really was a day later.
import { extent, field, middle } from "./area.js";
import { coastline } from "./seachart.js";

const SIDE = 7, GAP = 4, HIGH = 600 / 728, STEP = 0.16;                     // the frames have the shape of the photographs above them

// Which ones is decided by lot, and the lot is the fingerprint of the night. So nobody picks them, and everybody who looks sees the same.
export function lot(night, fingerprint, n = SIDE * SIDE) {
  let seed = parseInt(fingerprint.slice(0, 8), 16);
  const next = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32, all = [...Array(night.count).keys()].filter(k => night.truthAt(k, 0));
  for (let i = 0; i < Math.min(n, all.length); i++) { const j = i + Math.floor(next() * (all.length - i)); [all[i], all[j]] = [all[j], all[i]]; }
  return all.slice(0, n);
}

export async function sheet(canvas, night, picked, land) {
  const tracks = await Promise.all(picked.map(k => night.track(k))), pen = canvas.getContext("2d"), css = getComputedStyle(canvas), ink = name => css.getPropertyValue(`--${name}`).trim();
  const shores = picked.map(k => [night.lat[k], night.lon[k]]).map(([lat, lon]) => {                          // only the land that reaches into the frame
    const near = land.filter(({ box: [w, s, e, n] }) => n > lat - 2 && s < lat + 2 && [-360, 0, 360].some(turn => e + turn > lon - 4 && w + turn < lon + 4));
    return near.length ? new Path2D(coastline(near, lat, lon)) : null;
  });
  let turn = 0;

  function frame(i, w, h) {
    const k = picked[i], map = night.map(k, 0), truth = night.truthAt(k, 0), [me, mn] = middle(map), wide = extent(map) - Math.hypot(me, mn);
    const [west, east, south, north] = [Math.min(0, truth[0], me - wide), Math.max(0, truth[0], me + wide), Math.min(0, truth[1], mn - wide), Math.max(0, truth[1], mn + wide)];
    const scale = Math.min(w / (east - west), h / (north - south)) / (1 + STEP), cx = w / 2 - (east + west) / 2 * scale, cy = h / 2 + (north + south) / 2 * scale, at = ([e, n]) => [cx + e * scale, cy - n * scale];
    const line = (points, colour, width) => { pen.beginPath(); points.map(at).forEach((p, j) => pen[j ? "lineTo" : "moveTo"](...p)); pen.strokeStyle = colour; pen.lineWidth = width; pen.stroke(); };
    const ring = (p, r, colour, width, inside) => { pen.beginPath(); pen.arc(...at(p), r, 0, 2 * Math.PI); if (inside) { pen.fillStyle = inside; pen.fill(); } pen.strokeStyle = colour; pen.lineWidth = width; pen.stroke(); };
    pen.save();
    pen.translate((i % SIDE) * (w + GAP), Math.floor(i / SIDE) * (h + GAP));
    pen.beginPath(); pen.rect(0, 0, w, h); pen.clip();
    pen.fillStyle = ink("paper"); pen.fillRect(0, 0, w, h);
    const f = field(map, [0.25, 0.5, 0.75, 0.9], 64), shape = d3.contours().size([f.size, f.size]).smooth(true);
    f.levels.map((level, j) => [level, j]).reverse().forEach(([level, j]) => {
      pen.beginPath();
      for (const poly of shape.contour(f.values, level).coordinates) for (const r of poly) r.forEach(([a, b], n) => pen[n ? "lineTo" : "moveTo"](...at([f.west + a * f.cell, f.north - b * f.cell])));
      pen.fillStyle = ink(`t${j}`); pen.fill();
      if (j === 3) { pen.strokeStyle = ink("t0"); pen.lineWidth = 0.8; pen.stroke(); }
    });
    if (shores[i]) { pen.save(); pen.translate(cx, cy); pen.scale(scale, scale); pen.fillStyle = ink("land"); pen.fill(shores[i]); pen.strokeStyle = ink("shore"); pen.lineWidth = 0.9 / scale; pen.stroke(shores[i]); pen.restore(); }
    const fine = w < 70 ? 0.72 : 1;
    line(tracks[i].map(([, e, n]) => [e, n]), ink("ink"), 1.5 * fine);
    ring([0, 0], 2.6 * fine, ink("ink"), 0, ink("ink"));
    ring(truth, 4.6 * fine, ink("note"), 2 * fine, ink("paper"));
    pen.restore();
    pen.strokeStyle = ink("ink"); pen.lineWidth = 1; pen.strokeRect((i % SIDE) * (w + GAP) + 0.5, Math.floor(i / SIDE) * (h + GAP) + 0.5, w - 1, h - 1);
  }

  // The frames come one after the other, so that a slow phone stays quick.
  function draw() {
    const W = canvas.clientWidth, w = (W - (SIDE - 1) * GAP) / SIDE, h = w * HIGH, dots = Math.min(devicePixelRatio, 2.5), mine = ++turn;
    if (W < 100) return;
    canvas.width = Math.round(W * dots); canvas.height = Math.round((SIDE * h + (SIDE - 1) * GAP) * dots);
    pen.setTransform(dots, 0, 0, dots, 0, 0);
    let i = 0;
    const some = () => { if (mine !== turn) return; const end = performance.now() + 12; while (i < picked.length && performance.now() < end) frame(i++, w, h); if (i < picked.length) requestAnimationFrame(some); };
    some();
  }
  addEventListener("colours", draw);                                         // js/theme.js
  let width = 0;
  new ResizeObserver(() => { if (canvas.clientWidth !== width) { width = canvas.clientWidth; draw(); } }).observe(canvas);
}
