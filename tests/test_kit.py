import math

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from lastping.config import WIND_HOURS
from lastping.kit.dataset import thin
from lastping.kit.features import RECIPES, WINDY, Extend, Features, Scene, lag_drift, solve, turn
from lastping.kit.net import Head, Model, Products, export, surprise
from lastping.runner import predict

HOURS = -np.arange(121.0)


def scene(way, wind=(3.0, 1.0), lat=35.0, n=4, age=0.0, ok=None):
    """Inputs for n equal cases whose position (km) at hour t is way(t)."""
    at = way(HOURS)
    track = np.repeat((at - at[:1])[None], n, 0).astype("f4")
    ok = np.ones((n, 121), "f4") if ok is None else np.repeat(ok[None].astype("f4"), n, 0)
    return {k: torch.from_numpy(np.ascontiguousarray(v, "f4")) for k, v in {
        "track": track * ok[..., None], "track_ok": ok, "wind": np.tile(np.array(wind), (n, 33, 1)),
        "current": np.full((n, 4, 5, 5, 2), 0.1), "current_ok": np.ones((n, 4, 5, 5)), "satellite": np.full((n, 5, 5, 2), 0.05),
        "satellite_ok": np.ones((n, 5, 5)), "place": np.tile([lat, 10.0, age], (n, 1))}.items()}


def straight(t, east=12.0, north=5.0):
    return np.stack([east * t / 24, north * t / 24], 1)


def test_solve_is_a_linear_solver():
    r = np.random.default_rng(0)
    a = r.normal(size=(5, 3, 8, 8))
    a = a @ a.swapaxes(-1, -2) + np.eye(8)
    b = r.normal(size=(5, 3, 8))
    got = solve(torch.from_numpy(a), torch.from_numpy(b)).numpy()
    assert np.allclose(got, np.linalg.solve(a, b[..., None])[..., 0], atol=1e-9)


def test_a_straight_drift_goes_on_straight():
    s = Scene()(**scene(straight))
    future, rough, _ = Extend(RECIPES + WINDY)(s)
    assert torch.allclose(s["track"][:, 24], torch.tensor([-13.0, 0.0]), atol=1e-4)      # turned along +x
    assert torch.allclose(future[:, :8], torch.tensor([13.0, 0.0]).expand(4, 8, 3, 2), atol=0.15)
    assert rough.max() < 0.3


def test_inertial_circles_are_continued():
    lat, day = 50.0, 24.0
    rate = 4 * math.pi / 23.9345 * math.sin(math.radians(lat))

    def way(t):
        return straight(t) + 3 * np.stack([np.cos(-rate * t), np.sin(-rate * t)], 1)      # clockwise in the north

    x = scene(way, lat=lat)
    s = Scene()(**x)
    future, _, _ = Extend()(s)
    want = torch.tensor((way(np.array([day])) - way(np.array([0.0])))[0], dtype=torch.float32)
    got = turn(future[:, 5, 0], s["u"], back=True)
    assert torch.allclose(got, want.expand(4, 2), atol=0.35)
    plain = turn(future[:, 1, 0], s["u"], back=True)
    assert (plain - want).norm(dim=1).min() > 1.0                    # the plain line misses it


def test_wind_push_is_learned_from_the_track():
    hours = np.array(WIND_HOURS)
    blow = np.where(hours < -48, 12.0, np.where(hours < 0, -4.0, 14.0))
    w = np.stack([blow, 0 * blow], 1)
    fine = np.interp(np.arange(-120, 73), hours, blow) * 86.4 / 24
    way_e = np.r_[0, np.cumsum((fine[1:] + fine[:-1]) / 2)]
    way_e -= way_e[120]

    def way(t):
        i = np.round(t).astype(int) + 120
        return np.stack([0.02 * way_e[i] + 6 * t / 24, 4 * t / 24], 1)

    x = scene(way)
    x["wind"] = torch.from_numpy(np.repeat(w[None], 4, 0).astype("f4"))
    s = Scene()(**x)
    future, _, _ = Extend(RECIPES + WINDY)(s)
    want = torch.tensor(way(np.array([24.0]))[0], dtype=torch.float32)
    got = turn(future[:, :, 0], s["u"][:, None], back=True)
    miss = (got - want).norm(dim=-1)[0]
    assert miss[12] < 3 < miss[1]                                       # with wind close, without far


def test_missing_hours_repeat_the_shorter_drift():
    ok = np.ones(121)
    ok[[1, 6, 60]] = 0
    x = scene(straight, ok=ok)
    v = lag_drift(x["track"], x["track_ok"])
    assert torch.allclose(v, torch.tensor([12.0, 5.0]).expand(4, 24, 2), atol=1e-3)


def only(*hours):
    return np.isin(np.arange(121), hours).astype("f4")


@pytest.mark.parametrize("hours", [(0, 24, 48), (0, 23, 47, 70), (0, 16, 32), (0, 14, 21, 28)])
def test_a_tracker_that_reports_rarely_has_a_drift_too(hours):
    x = scene(straight, ok=only(*hours))
    s = Scene()(**x)
    assert torch.allclose(s["u"], torch.tensor([12.0, 5.0]) / 13, atol=1e-4)
    v = lag_drift(x["track"], x["track_ok"])
    assert torch.allclose(v, torch.tensor([12.0, 5.0]).expand(4, 24, 2), atol=1e-3)
    f = Features(True)(**x)
    assert all(torch.isfinite(f[k]).all() for k in f)
    assert torch.allclose(f["numbers"][:, -2:].exp() - 1, torch.tensor([sum(0 < h < 25 for h in hours), len(hours) - 1.0]), atol=1e-3)


def test_the_formulas_do_not_look_at_how_much_is_known():
    f = Features(True)(**scene(straight))
    for kind in ("plain", "strong"):
        view = Head(kind).view
        assert torch.equal(view(f), view({**f, "numbers": f["numbers"].index_fill(1, torch.tensor([40, 41]), 9.0)}))


def test_thinned_tracks_look_like_a_tracker_that_saves_its_battery():
    ok = np.ones((4, 121), "f4")
    ok[1, 24] = 0                                                # the report of that hour was lost: the next one counts
    ok[3, 13:] = 0
    x = {"track": np.ones((4, 121, 2), "f4") * ok[..., None], "track_ok": ok, "place": np.zeros((4, 3))}
    y = thin(x, np.array([24.0, 24.0, 5.5, 14.0]))
    assert [list(np.flatnonzero(r)) for r in y["track_ok"][:3]] == [
        [0, 24, 48, 72, 96, 120], [0, 25, 48, 72, 96, 120],
        [0, 6, 11, 17, 22, 28, 33, 39, 44, 50, 55, 61, 66, 72, 77, 83, 88, 94, 99, 105, 110, 116]]
    assert (y["track_ok"][3] == ok[3]).all()                     # thinner than this no last day would be left
    assert (y["track"][..., 0] == y["track_ok"]).all() and y["place"] is x["place"] and (x["track_ok"][0] == 1).all()


def model(kind):
    torch.manual_seed(1)
    m = Model(kind)
    r = np.random.default_rng(5)
    many = scene(lambda t: straight(t) + np.cumsum(r.normal(0, .3, (121, 2)), 0), n=1)
    many = {k: torch.cat([v] * 64) + 0.05 * torch.randn(64, *v.shape[1:]) * (0 if "ok" in k or k == "place" else 1)
            for k, v in many.items()}
    m.head.fit_scale(m.features(**many))
    for p in m.head.parameters():
        torch.nn.init.normal_(p, 0, 0.05)
    return m.eval()


def turned(x, angle):
    c, s = math.cos(angle), math.sin(angle)
    r = torch.tensor([[c, s], [-s, c]])
    y = dict(x)
    for k in ("track", "wind", "current", "satellite"):
        y[k] = x[k] @ r
    return y


def test_the_formula_keeps_its_head_where_a_map_is_missing():
    """Few buoys have no satellite current. Weights of their own would be learned from a handful of examples."""
    r = np.random.default_rng(0)
    f = {"vectors": torch.from_numpy(r.normal(size=(4, 83, 2)).astype("f4")), "numbers": torch.from_numpy(r.random((4, 42)).astype("f4"))}
    there = {**f, "numbers": f["numbers"].index_fill(1, torch.tensor([10]), 1.0)}
    gone = {**f, "numbers": f["numbers"].index_fill(1, torch.tensor([10]), 0.0)}
    p = Products()
    assert ((p(there) != p(gone)).sum(1) == 1).all()
    out = torch.full((1, 3, 4), 9.0, requires_grad=True)
    surprise(out, torch.zeros(1, 3, 2), torch.ones(1, 3))[0].sum().backward()
    assert (out.grad[..., 2:] > 0).all()                      # a size far beyond the limits is pulled back


@pytest.mark.parametrize("kind", ["plain", "strong", "starter", "wind"])
def test_turning_the_sea_turns_the_map(kind):
    m, x = model(kind), scene(lambda t: straight(t) + np.stack([np.sin(t / 5), np.cos(t / 7)], 1), n=2)
    with torch.no_grad():
        a, b = m(**x), m(**turned(x, 1.1))
    w = a[..., 1:3] @ torch.tensor([[math.cos(1.1), math.sin(1.1)], [-math.sin(1.1), math.cos(1.1)]])
    assert torch.allclose(b[..., 1:3], w, atol=2e-3, rtol=1e-3)
    assert torch.allclose(b[..., 3:5], a[..., 3:5], rtol=2e-3)
    assert torch.allclose(torch.cos(2 * (b[..., 5] - a[..., 5] - 1.1)), torch.ones(()), atol=1e-4)


def test_the_south_is_the_mirror_of_the_north():
    m, x = model("wind"), scene(lambda t: straight(t) + np.stack([np.sin(t / 5), np.cos(t / 7)], 1), n=2)
    y = {k: v * torch.tensor([1.0, -1.0]) if v.shape[-1] == 2 else v for k, v in x.items()}
    y["place"] = x["place"] * torch.tensor([-1.0, 1.0, 1.0])
    with torch.no_grad():
        a, b = m(**x), m(**y)
    assert torch.allclose(b[..., 1:3], a[..., 1:3] * torch.tensor([1.0, -1.0]), atol=2e-3, rtol=1e-3)
    assert torch.allclose(b[..., 3:5], a[..., 3:5], rtol=2e-3)


@pytest.mark.parametrize("kind", ["plain", "strong", "starter", "wind"])
def test_the_file_answers_like_the_network(kind, tmp_path):
    m = model(kind)
    r = np.random.default_rng(2)
    x = scene(lambda t: straight(t) + np.cumsum(r.normal(0, .3, (121, 2)), 0), n=6, age=0.5)
    x["track"] = x["track"] + torch.from_numpy(r.normal(0, .2, (6, 121, 2)).astype("f4"))
    x["track"][:, 0] = 0
    x["track"][1, 24] = 0                                       # back at the very same place after a day
    x["track_ok"][2, 1:24] = x["track_ok"][2, 25:] = 0          # two known hours only
    x["track"][2] *= x["track_ok"][2, :, None]
    x["wind"][3] = 0
    x["current_ok"][4], x["satellite_ok"][4], x["current"][4], x["satellite"][4] = 0, 0, 0, 0
    x["place"][5, 0] = 0                                        # on the equator nothing turns
    export([m], tmp_path / "m.onnx")
    run = predict(tmp_path / "m.onnx", {k: v.numpy() for k, v in x.items()})
    with torch.no_grad():
        want = m(**x).numpy()
    assert run.unanswered == 0
    assert np.allclose(run.maps[:, :, 0, :5], want[:, :, 0, :5], atol=5e-3, rtol=3e-3)      # single precision, random weights


def test_an_average_is_one_map_with_one_ellipse_per_network(tmp_path):
    a, b = model("starter"), model("wind")
    export([a, b], tmp_path / "m.onnx")
    x = scene(straight, n=2)
    maps = predict(tmp_path / "m.onnx", {k: v.numpy() for k, v in x.items()}).maps
    assert np.allclose(maps[..., 0], [0.5, 0.5, 0, 0, 0])


def test_the_published_files_keep_their_head():
    """The files that every miner has to beat: straight drift, a rare tracker, no maps at all, the equator, the far south."""
    from lastping import validator

    x = scene(straight, n=5)
    for i, hours in (1, (0, 24, 48)), (4, (0, 12, 24, 36)):
        x["track_ok"][i] = torch.from_numpy(only(*hours))
        x["track"][i] *= x["track_ok"][i, :, None]
    for k in ("current", "current_ok", "satellite", "satellite_ok"):
        x[k][2] = 0
    x["place"][3, 0], x["place"][4, 0] = 0, -62
    for name in validator.BASES:
        run = predict(validator.BASE_FILES / f"{name}.onnx", {k: v.numpy() for k, v in x.items()})
        assert run.unanswered == 0, name
        m = run.maps[..., :1]
        centre, wide = (m * run.maps[..., 1:3]).sum(2), run.maps[..., 3:5].max((2, 3))
        assert (np.hypot(*(centre[:, 0] - [12, 5]).T) < 13).all() and (np.hypot(*centre[:, 2].T) < 90).all(), (name, centre)
        assert (wide < [40, 80, 120]).all(), (name, wide)


class Downstream(torch.nn.Module):
    """An idea as a miner would write it: the current 80 km to the east, and the length of the last day's drift."""

    def forward(self, f, **x):
        return x["current"][:, 0, 2, 4][:, None], x["track"][:, 24].norm(dim=1, keepdim=True)


def small_set(n=96):
    from lastping.kit.dataset import Dataset

    r = np.random.default_rng(3)
    x = {k: v.numpy().copy() for k, v in scene(straight, n=n).items()}
    way = r.normal(0, 12, (n, 1, 2)).astype("f4")
    x["track"] = way * (HOURS / 24)[None, :, None].astype("f4") + r.normal(0, 0.3, (n, 121, 2)).astype("f4")
    x["track"] -= x["track"][:, :1]
    x["current"] = r.normal(0, 0.3, x["current"].shape).astype("f4")
    return Dataset(x, way * np.array([1, 2, 3], "f4")[None, :, None], np.array(["1"] * n), np.array(["2026-11-01"] * n, "datetime64[D]"),
                   np.zeros(n, "i1"))


def test_an_own_idea_is_one_small_class(tmp_path):
    from lastping.kit.train import train

    d = small_set()
    plain, own = train("wind", d), train("wind", d, seeds=(0, 1), idea=Downstream())
    assert len(own[0].head.mean) == len(plain[0].head.mean) + 3                 # one vector and one number more
    x = {k: torch.from_numpy(v[:5]) for k, v in d.inputs.items()}
    vectors = own[0].features(**x)["vectors"][:, -1] - turn(x["current"][:, 0, 2, 4], own[0].features(**x)["u"])
    assert vectors.abs().max() < 1e-5                                           # the kit turns it like everything else
    export(own, tmp_path / "own.onnx")
    with torch.no_grad():
        want = torch.cat([m(**x) for m in own], 2)
    got = predict(tmp_path / "own.onnx", {k: v.numpy() for k, v in x.items()}).maps
    assert np.allclose(got[:, :, :2, 1:5], want[..., 1:5], atol=1e-2)
    with pytest.raises(ValueError, match="network"):
        train("strong", d, idea=Downstream())


def test_networks_with_an_own_idea_look_at_the_sea_once(tmp_path):
    """The heads are small, the features are not. Computed again for every network, they cost a miner most of the time that the file has."""
    import onnx

    from lastping.kit.net import Head, Model

    idea = Downstream()
    steps = []
    for n in (1, 3):
        export([Model("wind", Head("wind", 84, 43), idea).eval() for _ in range(n)], tmp_path / f"{n}.onnx")
        steps.append(len(onnx.load(tmp_path / f"{n}.onnx").graph.node))
    assert steps[1] - steps[0] < 2 * 60                                         # two more heads, not two more looks at the sea


def test_our_published_idea_looks_at_the_current_around():
    import pathlib
    import runpy

    idea = runpy.run_path(str(pathlib.Path(__file__).parents[1] / "examples" / "around.py"))["Idea"]()
    x = scene(straight)
    even, before = Features(True, idea)(**x)["vectors"], Features(True)(**x)["vectors"].shape[1]
    x["current"][:, 0, :, 3:] += 0.4                                            # faster water further east, the same water here
    uneven = Features(True, idea)(**x)["vectors"]
    assert even[:, before:].abs().max() < 1e-4 and uneven[:, before:].abs().max() > 1
    assert torch.allclose(even[:, :before], uneven[:, :before])                 # nothing that the kit makes itself has seen it


def test_a_larger_network_is_one_number():
    def layers(kind, **more):
        return [m.out_features for m in Head(kind, **more).net if isinstance(m, torch.nn.Linear)]

    assert layers("wind") == [128, 128, 12] and layers("wind", size=32) == [32, 32, 12]
    assert layers("strong", size=32) == [12]                                    # a formula has no such layers


@pytest.mark.parametrize("kind", ["plain", "strong", "starter", "wind"])
def test_everything_that_the_training_needs_goes_to_the_graphics_card(kind):
    """The machines of these tests have none. PyTorch's empty device complains like one when something was left behind."""
    from lastping.kit import train as kit

    d = small_set()
    head = kit.fit(kind, *kit.lessons(kind, d.inputs, d.xy), epochs=1, batch=4, device="meta")
    assert {x.device.type for x in [*head.parameters(), *head.buffers()]} == {"meta"}


def test_a_file_that_would_be_too_large_is_refused_before_the_training(monkeypatch):
    from lastping.kit import train as kit

    monkeypatch.setattr(kit, "fit", lambda *a, **k: pytest.fail("it was trained first"))
    with pytest.raises(ValueError, match="3 MB"):
        kit.train("wind", small_set(), seeds=range(5), size=384)


class Atlas(torch.nn.Module):
    """An idea with a table of its own, one row for every bit of latitude."""

    def __init__(self, rows):
        super().__init__()
        self.register_buffer("table", torch.rand(rows, 360))

    def forward(self, f, place, **x):
        return f["vectors"][:, :0], self.table[((place[:, 0] + 90) / 180 * (len(self.table) - 1)).long()][:, :1]


def test_what_an_idea_brings_along_counts_for_the_size_too(monkeypatch):
    from lastping.kit import train as kit

    class Trained(Exception):
        pass

    def fit(*a, **k):
        raise Trained

    monkeypatch.setattr(kit, "fit", fit)
    with pytest.raises(ValueError, match="3 MB"):
        kit.train("wind", small_set(), idea=Atlas(2200))                        # a table of 3.2 MB beside a small network
    with pytest.raises(Trained):
        kit.train("wind", small_set(), idea=Atlas(1700))                        # 2.4 MB: this one goes on to the training


class Careless(torch.nn.Module):
    """It changes what it was given."""

    def forward(self, f, track, **x):
        track.mul_(0)
        f["numbers"].add_(5)
        return f["vectors"][:, :0], track[:, 0, :1]


def test_an_own_idea_cannot_spoil_what_the_rest_learns_from():
    from lastping.kit.train import features

    d = small_set(8)
    x = {k: v.copy() for k, v in d.inputs.items()}
    want, got = features(True, x), features(True, x, Careless())
    assert np.array_equal(x["track"], d.inputs["track"])
    assert torch.equal(got["numbers"][:, :-1], want["numbers"]) and torch.equal(got["vectors"], want["vectors"])
