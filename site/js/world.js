// The whole ocean of one night: one dot per buoy.
import { el } from "./seachart.js";

export class WorldChart {
  constructor(box, topo, onPick) {
    Object.assign(this, { box, onPick });
    const W = 960, H = 470;
    this.projection = d3.geoNaturalEarth1().rotate([150, 0]).fitExtent([[4, 4], [W - 4, H - 4]], { type: "Sphere" });
    const path = d3.geoPath(this.projection);
    this.svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "worldchart", role: "img" });
    this.dots = el("g", { class: "dots" });
    this.ring = el("circle", { r: 8, class: "chosen", visibility: "hidden" });
    this.svg.append(el("path", { d: path({ type: "Sphere" }), class: "sea" }), el("path", { d: path(d3.geoGraticule10()), class: "lines" }),
      el("path", { d: path(topojson.feature(topo, topo.objects.land)), class: "land" }), el("path", { d: path({ type: "Sphere" }), class: "edge" }), this.dots, this.ring);
    box.append(this.svg);
    if (!onPick) return;                                      // a picture only
    const near = e => {
      const r = this.svg.getBoundingClientRect(), x = (e.clientX - r.left) * W / r.width, y = (e.clientY - r.top) * H / r.height;
      let best = -1, d = (18 * W / r.width) ** 2;
      this.at.forEach(([a, b], i) => { const q = (a - x) ** 2 + (b - y) ** 2; if (q < d) { d = q; best = i; } });
      return best;
    };
    this.svg.addEventListener("click", e => { const i = near(e); if (i >= 0) this.onPick(i); });
    this.svg.addEventListener("pointermove", e => { this.svg.style.cursor = near(e) >= 0 ? "pointer" : ""; });
  }

  show(night, h) {
    this.at = night.lat.map((lat, i) => this.projection([night.lon[i], lat]));
    const small = this.box.clientWidth < 600 ? 3.4 : 2.6;
    this.dots.replaceChildren(...this.at.map(([x, y], i) => {
      const s = night.truth[h] ? (night.swept[h][i] === null ? "lost" : night.swept[h][i] <= night.area90[h][i] ? "in" : "out") : "wait";
      return el("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: s === "lost" ? small * 0.7 : small, class: s });
    }));
    this.svg.setAttribute("aria-label", `World map with ${night.count} buoys`);
  }

  mark(i) {
    const [x, y] = this.at[i];
    this.ring.setAttribute("cx", x); this.ring.setAttribute("cy", y); this.ring.setAttribute("visibility", "visible");
  }
}
