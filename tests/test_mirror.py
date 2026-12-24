"""A record on the web, read by somebody else. It changes every day, and it may belong to a stranger."""

import datetime as dt
import http.server
import threading
import time

import pytest

from lastping import validator
from lastping.record import Record, open_record

NIGHT = "nights/2027-01-02"


@pytest.fixture
def web(tmp_path):
    """A server for a folder, the requests it has seen, and what it does with some names instead of answering."""
    folder, seen, odd = tmp_path / "web", [], {}
    folder.mkdir()

    class Page(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a):
            super().__init__(*a, directory=str(folder))

        def do_GET(self):
            seen.append(self.path[1:])
            (odd.get(self.path[1:].split("?")[0]) or type(self).send)(self)

        def send(self):
            super().do_GET()

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Record(folder), f"http://127.0.0.1:{server.server_port}", seen, odd
    server.shutdown()


def test_what_can_still_change_is_read_anew(web, tmp_path):
    record, url, seen, _ = web
    again = lambda: open_record(url, tmp_path / "cache")
    record.write("index.json", {"nights": [{"night": "2027-01-02"}]})
    record.write(f"{NIGHT}/night.json", {"valid": True})
    record.write(f"{NIGHT}/truth-24.npz", {})
    assert again().nights() == [dt.date(2027, 1, 2)] and again().night("2027-01-02") == {"valid": True} and again().has(f"{NIGHT}/truth-24.npz")
    assert any(x.startswith("index.json?") for x in seen) and f"{NIGHT}/truth-24.npz" in seen             # servers keep a page for some minutes
    record.write(f"{NIGHT}/night.json", {"valid": False})
    assert again().night("2027-01-02") == {"valid": False}
    record.write(f"{NIGHT}/scores.json", {"strong": {"score": 1.0}})
    assert again().scores() == {dt.date(2027, 1, 2): {"strong": 1.0}} and again().night("2027-01-02") == {"valid": False}
    count = len(seen)
    assert again().night("2027-01-02") == {"valid": False} and again().has(f"{NIGHT}/truth-24.npz") and len(seen) == count     # finished, so it stays


def test_a_mark_that_comes_late_is_read_anew(web, tmp_path):
    """A buoy adrift can mark its map when the night is long finished, and the maps for other software change with every night."""
    record, url, seen, _ = web
    names = f"{NIGHT}/adrift.json", "adrift/now.json", "adrift/42057.json", "watch/42057.geojson", "watch/feed.xml", "status.svg"
    record.write(f"{NIGHT}/scores.json", {})
    for body in b"1", b"2":
        for name in names:
            record.save_bytes(name, body)
        there = open_record(url, tmp_path / "cache")
        assert [there.body(name) for name in names] == [body] * len(names)
    assert all(any(x.startswith(name + "?") for x in seen) for name in names)


def test_the_newest_nights_are_the_newest(web, tmp_path):
    """`lastping verify 5` looks at the last five. Whoever writes the list could put the nights that nobody should look at somewhere else in it."""
    record, url, _, _ = web
    record.write("index.json", {"nights": [{"night": f"2027-01-{day:02d}"} for day in (2, 6, 7, 8, 3, 4, 5)]})
    assert open_record(url, tmp_path / "cache").nights() == [dt.date(2027, 1, day) for day in range(2, 9)]


@pytest.mark.parametrize("name", ["files/../../../planted.onnx", "/etc/passwd", "nights/2027-01-02/maps/..", "a//b", "a?b", "a#b", "a b"])
def test_no_name_leads_out_of_the_folder(web, tmp_path, name):
    _, url, seen, _ = web
    with pytest.raises(ValueError, match="no name"):
        open_record(url, tmp_path / "cache").has(name)
    assert not seen


def drip(page):
    page.send_response(200)
    page.end_headers()
    try:
        while True:
            page.wfile.write(b" ")
            page.wfile.flush()
            time.sleep(0.05)
    except OSError:
        pass


def flood(page):
    page.send_response(200)
    page.end_headers()
    try:
        while True:
            page.wfile.write(b" " * (1 << 20))
    except OSError:
        pass


@pytest.mark.parametrize("answer", [drip, flood])
def test_the_record_of_a_stranger_cannot_hold_the_job(web, tmp_path, answer):
    _, url, _, odd = web
    odd["entries.json"] = answer
    other, start = open_record(url, tmp_path / "cache", seconds=1), time.monotonic()
    assert validator._from_another(other, {"key": "a-1", "hotkey": "a"}, None) is None
    assert time.monotonic() - start < 5
    with pytest.raises(OSError):
        other.entries()
