"""The recipe of the button on one's own computer: the same loss as the page, five networks in one file, and an idea of one's own in it."""

import math
import pathlib
import runpy

import numpy as np
import onnx
import pytest
import torch

from lastping.config import MAX_FILE_BYTES
from lastping.kit import button
from lastping.kit.dataset import Dataset
from lastping.runner import predict
from lastping.score import loss
from test_kit import Downstream, small_set
from test_mine import leaning

EXAMPLES = pathlib.Path(__file__).parents[1] / "examples"


@pytest.fixture(scope="module")
def nights(tmp_path_factory):
    path = tmp_path_factory.mktemp("nights") / "small.npz"
    small_set().save(path)
    return path


def test_the_loss_is_the_one_of_the_page():
    r = torch.Generator().manual_seed(1)
    o, y, days = torch.randn(40, 15, generator=r) * 2, torch.randn(40, 3, 2, generator=r), torch.tensor([1.1, 2.2, 3.3]).expand(40, 3)
    y[3, 1] = math.nan
    v, known = button.surprise(o.reshape(40, 3, 5), y, days)
    want, there = leaning(o, y, days)
    assert torch.equal(known, there) and torch.allclose(v, want, atol=1e-4)


@pytest.mark.parametrize("idea", [None, Downstream(), runpy.run_path(str(EXAMPLES / "push.py"))["Idea"]()], ids=["ours", "one more", "push.py"])
def test_a_team_learns_and_its_file_says_the_same(nights, tmp_path, idea):
    x, y, days, night = lessons = button.look([nights], idea)
    said = []
    team, last = button.train(lessons, idea=idea, size=256, looks=96 * 60, log=said.append)
    assert str(last) == "2026-11-01" and len(said) >= 10
    losses = [float(s.split()[-1]) for s in said if "loss" in s]
    assert losses[-1] < losses[0] - 0.1                                    # it has learned something
    file = tmp_path / "own.onnx"
    file.write_bytes(button.to_file(team, {"learned_until": last}))
    inputs = {k: v[:12] for k, v in small_set().inputs.items()}
    run = predict(file, inputs)
    assert run.unanswered == 0 and file.stat().st_size < MAX_FILE_BYTES
    with torch.no_grad():
        want = team(*[torch.from_numpy(inputs[k]) for k in button.INPUTS]).numpy()
    assert np.allclose(run.maps[..., 1:3], want[..., 1:3], atol=0.5) and np.allclose(run.maps[..., 3:5], want[..., 3:5], rtol=0.02)
    assert {p.key: p.value for p in onnx.load(file).metadata_props} == {"learned_until": "2026-11-01"}
    assert np.isfinite(loss(run.maps, small_set().xy[:12])).all()


def test_large_numbers_keep_their_details_and_still_ones_are_left_out(nights):
    class Odd(torch.nn.Module):
        def forward(self, f, wind, **x):
            v = f["vectors"][:, 0, :1] / 100
            return f["vectors"][:, :0], torch.cat([1013 + v / 50, 1e7 * v, 1e-4 * v, 0 * v + 0.1], 1)

    said, lessons = [], button.look([nights], Odd())
    team, _ = button.train(lessons, idea=Odd(), size=256, looks=96 * 4, log=said.append)
    assert any("are left out" in s for s in said)
    x = {k: torch.from_numpy(np.asarray(v[:12], "f4")) for k, v in Dataset.load(nights).inputs.items()}          # stored in 16 bits
    f = team.features(**x)
    seen = (button.full_view(f) - team.mean) / team.scale
    learned = (lessons[0][:12, :-button.MORE] - team.mean) / team.scale
    assert (seen[:, -1] == 0).all() and seen[:, -2].std() > 0.3                    # only the one that never changes is left out, not the small one
    assert torch.allclose(seen.clamp(-6, 6), learned.clamp(-6, 6), atol=0.05)


def test_only_the_nights_that_it_may_know(nights):
    lessons = button.look([nights])
    lessons[3][::2] = np.datetime64("2026-12-01")
    lessons[0][::2] = math.nan                                                    # whoever looks at these gets nothing but NaN
    team, last = button.train(lessons, until="2026-11-21", size=256, looks=96 * 4)
    assert str(last) == "2026-11-01" and all(torch.isfinite(w).all() for w in team.weights)


def test_an_idea_that_makes_no_numbers_is_named(nights):
    class Broken(torch.nn.Module):
        def forward(self, f, track, **x):
            return f["vectors"][:, :0], track[:, 0, :1] / 0

    with pytest.raises(ValueError, match="not finite"):
        button.look([nights], Broken())


def test_a_team_that_would_be_too_large_is_refused_before_the_training(nights, monkeypatch):
    monkeypatch.setattr(button, "fit", lambda *a, **k: pytest.fail("it was trained first"))
    with pytest.raises(ValueError, match="3 MB"):
        button.train(button.look([nights]), size=512)
    with pytest.raises(ValueError, match="3 MB"):
        button.check(size=512)                                                     # and even before the download


def test_the_season_turns_over_the_year():
    a, b, c = button.season(np.array(["2026-07-16", "2026-01-15", "2026-10-15"], "M8[D]"))
    assert a > 0.99 and b < -0.99 and abs(c) < 0.05
