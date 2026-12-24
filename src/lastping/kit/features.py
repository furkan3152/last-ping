"""What a sailor would write down before drawing the map, as one torch module.

First the whole scene is turned so that the last day's drift points along +x, and the southern
hemisphere is mirrored. After that every buoy on earth looks alike, and a model needs far fewer
examples. Then the track is extended into the future in several classic ways: mean drift, drift
plus the slow circles the earth's rotation makes (inertial motion), plus tides, plus the wind.

Everything here is plain arithmetic, so it ends up inside the ONNX file.
"""

import math

import torch
from torch import nn

from ..config import HORIZONS, WIND_HOURS

LAGS = (1, 2, 3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 27, 30, 33, 36, 42, 48, 60, 72, 96, 120)
KM_DAY = 86.4                       # 1 m/s in km per day
RAD = math.pi / 180
FAR = 1e5                           # a ridge so strong that the term is switched off

# (memory in hours, terms, ridge): q curve, i inertial circle, m half-day tide, d daily tide, w wind
RECIPES = ((8, "", 0), (24, "", 0), (72, "", 0), (16, "i", .02), (30, "i", .02), (60, "i", .02), (30, "im", .02),
           (60, "im", .02), (60, "imd", .05), (48, "qim", .02), (24, "q", .02))
WINDY = ((30, "iw", .02), (60, "iw", .02), (120, "iw", .02), (60, "imw", .02), (120, "imdw", .05))
TERMS = "1tqimMdDw"
WIND_RIDGE = 1.0


def turn(v, u, back=False):
    """Rotate vectors [..., 2] so that `u` (unit vector) becomes +x, or back again."""
    x, y, c = v[..., 0], v[..., 1], u[..., 0]
    s = u[..., 1] if back else -u[..., 1]
    return torch.stack([x * c - y * s, x * s + y * c], -1)


def size(v):
    return torch.sqrt((v * v).sum(-1).clamp(min=1e-12))       # "+ 1e-12" would vanish in the exported file


def solve(a, b):
    """Gauss-Jordan elimination for small symmetric positive systems [..., n, n] x = [..., n]."""
    n = a.shape[-1]
    m = torch.cat([a, b.unsqueeze(-1)], -1)
    eye = torch.eye(n, dtype=a.dtype)
    for i in range(n):
        row = m[..., i:i + 1, :] / m[..., i:i + 1, i:i + 1]
        m = m - (m[..., :, i:i + 1] - eye[:, i:i + 1]) * row
    return m[..., n]


def day_drift(track, ok):
    """Drift in km per day since the report next to a day ago. Trackers that save their battery miss the full hour."""
    hours = torch.arange(121.0)
    near = ok * torch.exp(-5 * (hours - 24).abs())
    return -24 * (near[..., None] * track).sum(1) / (near * hours).sum(1, keepdim=True).clamp(min=1e-30)


class Scene(nn.Module):
    """Turn and mirror the inputs. Gives everything in km, km per day and hours."""

    def forward(self, track, track_ok, wind, current, current_ok, satellite, satellite_ok, place):
        drift = day_drift(track, track_ok)
        speed = size(drift)[:, None]
        east = torch.tensor([1.0, 0.0])
        u = torch.where(speed < 1e-3, east, drift / speed)             # back at the same place after a day: any direction
        mirror = torch.where(place[:, :1] < 0, -1.0, 1.0)              # [N, 1]
        flip = torch.cat([torch.ones_like(mirror), mirror], 1)         # [N, 2]
        t = turn(track, u[:, None]) * flip[:, None]
        w = turn(wind, u[:, None]) * flip[:, None] * KM_DAY
        c = turn(current[:, 0, 2, 2], u) * flip * KM_DAY
        s = turn(satellite[:, 2, 2], u) * flip * KM_DAY
        return {"track": t, "ok": track_ok, "wind": w, "current": c, "satellite": s, "u": u, "flip": flip,
                "has_current": current_ok[:, 0, 2, 2], "has_satellite": satellite_ok[:, 2, 2],
                "lat": place[:, 0].abs(), "age": place[:, 2]}


def wind_way():
    """Matrix from the 33 winds to the way (days times wind) covered between midnight and each hour."""
    hours = torch.arange(-120, 73, dtype=torch.float64)
    knots = torch.tensor(WIND_HOURS, dtype=torch.float64)
    tent = (1 - (hours[:, None] - knots[None]).abs() / 6).clamp(min=0)      # linear between the knots
    step = (tent[1:] + tent[:-1]) / 2 / 24
    way = torch.cat([torch.zeros(1, len(knots), dtype=torch.float64), step.cumsum(0)])
    return (way - way[120]).float()                                          # [193, 33], zero at midnight


class Extend(nn.Module):
    """Weighted least squares on the track, all recipes in one solve, then read off the future."""

    def __init__(self, recipes=RECIPES):
        super().__init__()
        back = -torch.arange(121.0)
        self.register_buffer("back", back)
        self.register_buffer("memory", torch.stack([torch.exp(back / tau) for tau, _, _ in recipes]))
        ridge = []
        for _, terms, r in recipes:
            on = {"1": 1e-4, "t": 1e-4}
            on.update({k: r for k in terms if k != "w"})
            on.update({k.upper(): r for k in terms if k in "md"})
            if "w" in terms:
                on["w"] = WIND_RIDGE
            ridge.append([on.get(k, FAR) for k in TERMS])
        self.register_buffer("ridge", torch.diag_embed(torch.tensor(ridge).repeat(1, 2)))   # real and imaginary parts
        way = wind_way()
        self.register_buffer("way_back", way[:121].flip(0) * 0.01)
        self.register_buffer("way_on", torch.stack([way[120 + h] for h in HORIZONS]) * 0.01)
        self.register_buffer("ahead", torch.tensor([float(h) for h in HORIZONS]))

    def basis(self, t, lat, way):
        """Complex value of every term at the hours t [N, T]: (real, imaginary) [N, T, 9]."""
        turn_rate = (4 * math.pi / 23.9345 * torch.sin(lat * RAD)).clamp(min=0.03)[:, None]
        one, zero = torch.ones_like(t), torch.zeros_like(t)
        a, b, c = turn_rate * t, 2 * math.pi / 12.42 * t, 2 * math.pi / 23.93 * t
        re = [one, t / 24, (t / 24) ** 2, torch.cos(a), torch.cos(b), torch.cos(b), torch.cos(c), torch.cos(c), way[..., 0]]
        im = [zero, zero, zero, -torch.sin(a), torch.sin(b), -torch.sin(b), torch.sin(c), -torch.sin(c), way[..., 1]]
        return torch.stack(re, -1), torch.stack(im, -1)

    def forward(self, s):
        track, ok = s["track"], s["ok"]
        n = track.shape[0]
        t = self.back.expand(n, 121)
        p, q = self.basis(t, s["lat"], self.way_back @ s["wind"])
        x_row, y_row = torch.cat([p, -q], -1), torch.cat([q, p], -1)         # x and y as sums over 18 numbers
        w = ok[:, None] * self.memory                                        # [N, R, 121]
        total = w.sum(-1, keepdim=True)
        k = x_row.shape[-1]
        outer = x_row[..., None] * x_row[:, :, None] + y_row[..., None] * y_row[:, :, None]
        g = (w @ outer.reshape(n, 121, k * k) / total).reshape(n, -1, k, k) + self.ridge
        r = w @ (x_row * track[..., :1] + y_row * track[..., 1:]) / total
        coef = solve(g, r)                                                   # [N, R, 18]
        miss = torch.stack([coef @ x_row.transpose(1, 2), coef @ y_row.transpose(1, 2)], -1) - track[:, None]
        rough = torch.sqrt((w[..., None] * miss * miss).sum((-1, -2)) / total[..., 0] + 1e-9)
        now = s["age"][:, None]
        pa, qa = self.basis(self.ahead.expand(n, 3) + now, s["lat"], self.way_on @ s["wind"])
        p0, q0 = self.basis(torch.zeros_like(now), s["lat"], torch.zeros(n, 1, 2, dtype=track.dtype))
        dx, dy = torch.cat([pa - p0, q0 - qa], -1), torch.cat([qa - q0, pa - p0], -1)
        days = (self.ahead + now) / 24
        future = torch.stack([coef @ dx.transpose(1, 2), coef @ dy.transpose(1, 2)], -1) / days[:, None, :, None]
        circles = torch.sqrt(coef[..., 3:8] ** 2 + coef[..., 12:17] ** 2 + 1e-9)
        return future, rough, circles                                        # [N, R, 3, 2] km per day, [N, R], [N, R, 5]


def lag_drift(track, ok):
    """Mean drift over the last 1, 2, ... 120 hours; a missing hour repeats the shorter one."""
    last, out = day_drift(track, ok), []
    for h in LAGS:
        last = torch.where(ok[:, h:h + 1] > 0, -track[:, h] * (24.0 / h), last)
        out.append(last)
    return torch.stack(out, 1)                                               # [N, 24, 2]


class Features(nn.Module):
    """All numbers the published models look at. `wind=True` adds how the object answered past winds.

    `idea` is a module of your own. It is called with these features and the raw inputs, and returns what the network should know as well:
    vectors [N, any, 2] east and north, and plain numbers [N, any]. Nothing in it is learned.
    """

    def __init__(self, wind=False, idea=None):
        super().__init__()
        self.wind, self.idea = wind, idea
        self.scene = Scene()
        self.extend = Extend(RECIPES + WINDY if wind else RECIPES)
        ahead = torch.tensor(WIND_HOURS)
        day = lambda a, b: ((ahead >= a) & (ahead <= b)).float() / ((ahead >= a) & (ahead <= b)).sum()
        self.register_buffer("mean_wind", torch.stack([day(0, 24), day(24, 48), day(48, 72)]))
        self.register_buffer("ahead", torch.tensor([float(h) for h in HORIZONS]))
        self.register_buffer("past_wind", torch.stack([day(-24, 0), day(-48, -24), day(-72, -48)]))

    def forward(self, **x):
        s = self.scene(**x)
        lag = lag_drift(s["track"], s["ok"])
        future, rough, circles = self.extend(s)
        v = lag[:, 13]
        wind = self.mean_wind @ s["wind"]
        low = lambda a: torch.log1p(size(a))
        gap = lambda a: low(a - v)
        vectors = [lag, s["current"][:, None], s["satellite"][:, None], wind, future.flatten(1, 2)]
        sl = torch.sin(s["lat"] * RAD)
        plain = [sl, low(v), low(s["current"]), *[low(wind[:, i]) for i in range(3)], gap(lag[:, 0]), gap(s["current"]),
                 gap(s["satellite"]), s["has_current"], s["has_satellite"]]
        more = [*[gap(lag[:, i]) for i in (3, 7, 18, 21, 23)], low(future[:, 3, 0] - future[:, 1, 0]),
                low(future[:, 6, 0] - future[:, 0, 0]), low(future[:, 8, 0] - future[:, 6, 0])]
        numbers = [torch.stack(plain + more, 1), torch.log1p(rough), torch.log1p(circles[:, 7, :3])]
        if self.wind:
            past = self.past_wind @ s["wind"]
            vectors += [past, wind - past[:, :1]]
            numbers.append(torch.stack([low(past[:, 0]), low(wind[:, 0] - past[:, 0])], 1))
        numbers.append(torch.log1p(torch.stack([s["ok"][:, 1:25].sum(1), s["ok"][:, 1:].sum(1)], 1)))     # how much is known
        f = {"vectors": torch.cat(vectors, 1), "numbers": torch.cat(numbers, 1), "u": s["u"], "flip": s["flip"],
             "days": (self.ahead + s["age"][:, None]) / 24}
        if self.idea is not None:
            copy = lambda d: {k: v.clone() for k, v in d.items()}                # whatever it does to them stays with it
            v, n = self.idea(copy(f), **copy(x))
            v = turn(v, s["u"][:, None]) * s["flip"][:, None]
            f = {**f, "vectors": torch.cat([f["vectors"], v], 1), "numbers": torch.cat([f["numbers"], n], 1)}
        return f
