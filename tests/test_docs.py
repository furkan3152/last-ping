"""Every command that our texts print can be typed as it stands, and a number that stands in several texts is the same in all of them."""

import argparse
import pathlib
import re
import runpy
import shlex
import sys

import pytest

from lastping.cli import main

ROOT = pathlib.Path(__file__).parents[1]
TEXTS = [ROOT / "README.md", ROOT / "JUDGES.md", ROOT / "CONTRIBUTING.md", *sorted((ROOT / "docs").glob("*.md")), ROOT / "docs/first-file.ipynb", ROOT / "deploy/README.md"]
PLACES = {"NETUID": "1", "FIRST": "2026-11-01", "LAST": "2026-11-02", "5...": "5F"}


def printed(start):
    """Every command of our texts that begins with `start` and goes on after it."""
    found = {}
    for text in TEXTS:
        body = text.read_text(encoding="utf-8").replace("\\n", "\n")
        for words in re.findall(rf"{start}([^`\n#|\"]*)", body):
            words = [PLACES.get(w, w) for w in shlex.split(words)]
            if words:
                found.setdefault(" ".join(words), (text.name, words))
    return [pytest.param(where, words, id=line[:60]) for line, (where, words) in found.items()]


class Understood(Exception):
    pass


@pytest.fixture
def only_read(monkeypatch):
    """The program reads its command and stops there."""
    real = argparse.ArgumentParser.parse_args

    def read(self, args=None, namespace=None):
        real(self, args, namespace)
        raise Understood

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", read)


@pytest.mark.parametrize("where,words", printed(r"(?<![\w.])lastping (?=[a-z]+ )"))
def test_a_printed_lastping_command_is_understood(where, words, only_read):
    with pytest.raises(Understood):
        main(words)


@pytest.mark.parametrize("where,words", printed(r"python tools/(?=\w+\.py)"))
def test_a_printed_tool_is_understood(where, words, only_read, monkeypatch):
    monkeypatch.setattr(sys, "path", [str(ROOT / "tools"), *sys.path])
    monkeypatch.setattr(sys, "argv", words)
    try:
        tool = runpy.run_path(str(ROOT / "tools" / words[0]), run_name="read only")
    except ModuleNotFoundError as e:
        pytest.skip(f"{e.name} is not installed here")
    with pytest.raises(Understood):
        tool["main"]()


@pytest.mark.parametrize("text", TEXTS, ids=lambda p: p.name)
def test_every_file_that_a_command_names_is_there(text):
    """Commands of the repository run in its folder. What a reader makes or downloads is not ours."""
    for name in re.findall(r"(?:python|pytest|--idea|=)\s*((?:tools|tests|examples|src|deploy)/[\w./-]+)", text.read_text(encoding="utf-8")):
        assert (ROOT / name).exists(), name


def test_the_front_texts_say_the_numbers_of_the_evidence():
    """A few numbers stand in several places. Their home is docs/evidence.md, and every other place has to follow it."""
    read = lambda name: " ".join((ROOT / name).read_text(encoding="utf-8").replace("&nbsp;", " ").split())
    evidence = (ROOT / "docs/evidence.md").read_text(encoding="utf-8")
    row = lambda start, cell: re.search(rf"^\| \**{start}[^|]*\|(.*)\|$", evidence, re.M)[1].split("|")[cell].strip()
    plain, corrected, ours = (row(name, 3) for name in ("OpenDrift as it is, with the maps worked out afterwards", "OpenDrift corrected with the track", "Five networks, the best of the five free files that every miner starts from"))
    honest, cheats, crowd = row(r"Our rules\*", 0), row("Everybody is paid for how good the file is", 1), row("The same, and 60 more accounts", 1)
    lies, wrong = row("The check now, all lies together", 0), re.search(r"(\d+) of the lies end with the word `WRONG`", evidence)[1]
    buoys, best = re.search(r"([\d,]+) buoys, [\d,]+ places", evidence)[1], re.search(r"it needed ([\d.]+%) less sea", " ".join(evidence.split()))[1]
    button = row("our first full run", 1).strip("*-")
    quick, slow = (round(float(row(way, i).strip("*-%"))) for way, i in (("Quick", 2), ("Slow and thorough", 2)))
    live = [round(float(row(way, 3).strip("*-%"))) for way in ("Quick", "Slow and thorough")]
    subnet = re.search(r'key: NETUID\s+value: "(\d+)"', (ROOT / "deploy/render.yaml").read_text())[1]
    said = {
        "README.md": [f"number {subnet} on the testnet", f"On {buoys} buoys", f"left {plain} to search after a day, and {corrected} when", f"The best of the five free files that every miner starts from: {ours}.",
                      f"together got {honest} of what miners could earn", f"all {lies} lies", f"It calls {wrong} of them wrong", f"needed {quick} to {slow}% less sea than the best free file", f"{live[0]} to {live[1]}% less"],
        "JUDGES.md": [f"subnet **{subnet}**", f"[{ours} to search]", f"the free drift program of the Norwegian weather service, {plain.split()[0]}, or {corrected.split()[0]} when", f"the five would have got {cheats}, and all together {crowd}",
                      f"[{lies} lies]", f"{wrong} are called wrong", f"the networks of the first button needed {button} less sea", f"needed {quick} to {slow}% less at home"],
        "docs/miner.md": [f"and {best} less than the best file that [our own team]", f"The first button had -{button}"],
        "docs/first-file.ipynb": [f"that file needed {best} less sea than the best of ours"],
        "docs/business.md": [f"left {plain} to search", f"9.5 km and {corrected}", f"km and {ours}"],
        "site/index.html": [f"subnet {subnet} on the testnet", *(f"<dt>{name}</dt><dd>{area}</dd>" for name, area in (("OpenDrift", plain), ("OpenDrift corrected", corrected), ("Our free file", ours)))]}
    assert [(name, words) for name, all_words in said.items() for words in all_words if words not in read(name)] == []


def test_the_guide_names_the_runtime_that_the_validators_use():
    """A miner asked for it: with another version the same file may not even open."""
    guide, pinned = (ROOT / "docs/miner.md").read_text(encoding="utf-8"), (ROOT / "deploy/versions.txt").read_text(encoding="utf-8")
    page = (ROOT / "site/vendor/LICENSES.txt").read_text(encoding="utf-8")
    for name, where, mark in (("onnxruntime", pinned, "=="), ("onnxruntime-web", page, " ")):
        version = re.search(rf"^{name}{mark}(\S+)", where, re.M)[1]
        assert f"`{name}` {version} " in guide
