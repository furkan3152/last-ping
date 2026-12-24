"""Every command that our texts print can be typed as it stands."""

import argparse
import pathlib
import re
import runpy
import shlex
import sys

import pytest

from lastping.cli import main

ROOT = pathlib.Path(__file__).parents[1]
TEXTS = [ROOT / "README.md", ROOT / "JUDGES.md", *sorted((ROOT / "docs").glob("*.md")), ROOT / "docs/first-file.ipynb", ROOT / "deploy/README.md"]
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
