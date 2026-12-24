"""The server job against a real git repository. Only the long middle part, the work itself, is replaced."""

import importlib.util
import pathlib
import subprocess

import pytest

pytest.importorskip("bittensor"), pytest.importorskip("cryptography")
if not hasattr(__import__("os"), "fork"):
    pytest.skip("a validator runs on Linux", allow_module_level=True)


def git(where, *words):
    who = ["-c", "user.name=Somebody", "-c", "user.email=else@example.org"]
    return subprocess.run(["git", "-C", str(where), *who, *words], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def server(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("nightly", pathlib.Path(__file__).parents[1] / "deploy/nightly.py")
    nightly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nightly)
    hub, person = tmp_path / "hub.git", tmp_path / "person"
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch", "main", str(hub)], check=True)
    subprocess.run(["git", "clone", "--quiet", str(hub), str(person)], check=True, capture_output=True)
    for name, text in {"README.md": "hello", "index.json": "0", "rehearsal/big": "x", "nights/1/night.json": "{}", ".gitignore": "*.part\n"}.items():
        (person / name).parent.mkdir(parents=True, exist_ok=True)
        (person / name).write_text(text)
    git(person, "add", "--all"), git(person, "commit", "-m", "start"), git(person, "push", "--quiet", "origin", "HEAD:main")
    monkeypatch.setattr(nightly, "RECORD", tmp_path / "work")
    monkeypatch.setattr(nightly.time, "sleep", lambda s: None)
    monkeypatch.setenv("RECORD_REPO", f"file://{hub}")
    monkeypatch.setenv("HOME", str(tmp_path / "nobody"))                 # no name and no address in any git settings
    monkeypatch.setenv("AUTHOR", "Nightly <nightly@example.org>")
    monkeypatch.delenv("NETUID", raising=False)
    return nightly, person


def work(nightly, monkeypatch, do, code=0):
    monkeypatch.setattr(nightly, "job", lambda: do(nightly.RECORD) or code)


def published(person, name):
    git(person, "pull", "--quiet", "--rebase", "origin", "main")
    return (person / name).read_text()


def test_a_pass_sends_what_it_wrote(server, monkeypatch):
    nightly, person = server
    work(nightly, monkeypatch, lambda r: (r / "index.json").write_text("1") and None, code=1)
    assert nightly.one_pass() == 1                                          # the record is sent although a person has to look
    assert published(person, "index.json") == "1" and not (nightly.RECORD / "rehearsal").exists()
    assert git(person, "log", "-1", "--format=%an %ae %cn %ce").strip() == "Nightly nightly@example.org Nightly nightly@example.org"
    work(nightly, monkeypatch, lambda r: None)
    before = git(person, "rev-parse", "HEAD")
    assert nightly.one_pass() == 0 and published(person, "index.json") == "1" and git(person, "rev-parse", "HEAD") == before


def test_a_killed_pass_loses_nothing(server, monkeypatch):
    nightly, person = server
    nightly.ready()
    (nightly.RECORD / "payments.jsonl").write_text("paid")
    (nightly.RECORD / "index.json").write_text("half way")
    (nightly.RECORD / "view.json.part").write_text("half a file")
    work(nightly, monkeypatch, lambda r: (r / "index.json").write_text("2") and None)
    assert nightly.one_pass() == 0
    assert published(person, "payments.jsonl") == "paid" and published(person, "index.json") == "2" and not (person / "view.json.part").exists()


def test_somebody_may_write_to_the_record_at_the_same_time(server, monkeypatch):
    nightly, person = server

    def both(r):
        (person / "README.md").write_text("better words")
        git(person, "commit", "--all", "-m", "words"), git(person, "push", "--quiet", "origin", "HEAD:main")
        (r / "index.json").write_text("3")

    work(nightly, monkeypatch, both)
    assert nightly.one_pass() == 0 and published(person, "index.json") == "3" and published(person, "README.md") == "better words"


def test_a_conflict_costs_one_pass_not_all(server, monkeypatch):
    nightly, person = server

    def clash(r):
        (person / "index.json").write_text("theirs")
        git(person, "commit", "--all", "-m", "words"), git(person, "push", "--quiet", "origin", "HEAD:main")
        (r / "index.json").write_text("ours")

    work(nightly, monkeypatch, clash)
    with pytest.raises(RuntimeError, match="could not be sent"):
        nightly.one_pass()
    work(nightly, monkeypatch, lambda r: (r / "index.json").write_text("4") and None)
    assert nightly.one_pass() == 0 and published(person, "index.json") == "4"


@pytest.mark.parametrize("damage", ["no git", "no nights", "lock"])
def test_a_broken_folder_is_fetched_again(server, monkeypatch, damage):
    nightly, person = server
    if damage == "no git":
        (nightly.RECORD / ".git").mkdir(parents=True)
    else:
        nightly.ready()
        if damage == "lock":
            (nightly.RECORD / ".git/index.lock").touch()
            (nightly.RECORD / "index.json").write_text("5")
        else:
            nightly.RECORD.with_name("work.new").mkdir()
            (nightly.RECORD.with_name("work.new") / "left over").touch()
            subprocess.run(["rm", "-rf", str(nightly.RECORD)], check=True)
    work(nightly, monkeypatch, lambda r: (r / "index.json").write_text(f"{(r / 'nights/1/night.json').read_text()} fine") and None)
    assert nightly.one_pass() == 0 and published(person, "index.json") == "{} fine"


def test_nothing_is_signed_that_cannot_be_published(server, monkeypatch):
    """A key that may read and not write. Fingerprints and weights without a record would accuse an honest validator for ever."""
    nightly, person = server
    nightly.ready()
    git(nightly.RECORD, "remote", "set-url", "--push", "origin", "file:///nowhere")
    began = []
    work(nightly, monkeypatch, lambda r: began.append(1))
    with pytest.raises(RuntimeError, match="git push failed"):
        nightly.one_pass()
    assert not began


def test_without_a_connection_the_folder_is_kept(server, monkeypatch):
    nightly, person = server
    nightly.ready()
    (nightly.RECORD / "payments.jsonl").write_text("paid")
    monkeypatch.setenv("RECORD_REPO", "file:///nowhere")
    git(nightly.RECORD, "remote", "set-url", "origin", "file:///nowhere")
    with pytest.raises(RuntimeError):
        nightly.one_pass()
    assert (nightly.RECORD / "payments.jsonl").read_text() == "paid"


def test_a_second_validator_has_a_key_and_a_branch_of_its_own(server, monkeypatch):
    """It works from the same secret, but it signs with another key and writes into another branch."""
    nightly, person = server
    git(person, "push", "--quiet", "origin", "main:second")
    monkeypatch.setenv("SECRET", "0123456789" * 4)
    first = nightly.hotkey().ss58_address, nightly.part(b"record")
    monkeypatch.setenv("VALIDATOR", "second"), monkeypatch.setenv("RECORD_BRANCH", "second")
    assert nightly.hotkey().ss58_address != first[0] and nightly.part(b"record") == first[1]
    work(nightly, monkeypatch, lambda r: (r / "index.json").write_text("mine") and None)
    assert nightly.one_pass() == 0 and nightly.one_pass() == 0
    git(person, "fetch", "--quiet", "origin")
    assert git(person, "show", "origin/second:index.json") == "mine" and git(person, "show", "origin/main:index.json") == "0"


def test_the_options_of_the_job_reach_it(server, monkeypatch):
    nightly, _ = server
    seen = []
    monkeypatch.setattr(nightly.subprocess, "run", lambda words, **k: seen.append(words[3:]) or type("R", (), {"returncode": 0}))
    monkeypatch.setenv("JOB_OPTIONS", "--exam-only"), monkeypatch.setenv("NETUID", "7")
    nightly.job("--unsigned")
    assert seen[0][-2:] == ["--exam-only", "--unsigned"] and "7" in seen[0]
