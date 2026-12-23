import hashlib
import io

import pytest

from lastping import locks
from lastping.locks import BadLock, fetch, fits, lock_text, parse

ME, OTHER = "5F" + "a" * 46, "5G" + "b" * 46
FILE = b"model bytes"
SHA = hashlib.sha256(FILE).hexdigest()
URL = "https://example.org/files/model.onnx"


def test_a_lock_fits_only_its_owner_and_its_file():
    lock = parse(lock_text(ME, SHA, URL))
    assert lock.url == URL
    assert fits(lock, ME, FILE)
    assert not fits(lock, OTHER, FILE)
    assert not fits(lock, ME, FILE + b"!")


@pytest.mark.parametrize("text", [
    "", "hello", "lastping1:abc:https://example.org/m", "lastping2:" + "0" * 64 + ":" + URL,
    "lastping1:" + "0" * 64 + ":http://example.org/m", "lastping1:" + "0" * 64 + ":ftp://example.org/m",
    "lastping1:" + "0" * 64 + ":https://user:pw@example.org/m", "lastping1:" + "0" * 64 + ":https://example.org:22/m",
    "lastping1:" + "0" * 64 + ":https://exa mple.org/m", "lastping1:" + "g" * 64 + ":" + URL,
    "lastping1:" + "0" * 64 + ":https://example.org/" + "x" * 500])
def test_texts_that_are_not_locks(text):
    with pytest.raises(BadLock):
        parse(text)


def test_a_lock_that_does_not_fit_on_chain_is_not_written():
    with pytest.raises(BadLock):
        lock_text(ME, SHA, "https://example.org/" + "x" * 500)


class Page(io.BytesIO):
    def __init__(self, body=b"", status=200, location=None):
        super().__init__(body)
        self.status, self.headers = status, {"Location": location} if location else {}

    def close(self):
        self.seek(0)                    # the same page can be asked for twice


@pytest.fixture
def web(monkeypatch):
    pages, names = {}, {"example.org": "93.184.216.34", "cdn.example.net": "93.184.216.35", "inside.example": "10.0.0.7",
                        "metadata.example": "169.254.169.254", "six.example": "::1"}
    monkeypatch.setattr(locks, "_proxied", lambda: False)
    monkeypatch.setattr(locks.socket, "getaddrinfo", lambda h, *a, **k: [(0, 0, 0, "", (names[h], 443))])
    monkeypatch.setattr(locks, "_open", lambda url, timeout: pages[url])
    return pages


def test_fetch_follows_a_public_redirect(web):
    web[URL] = Page(status=302, location="https://cdn.example.net/x")
    web["https://cdn.example.net/x"] = Page(FILE)
    assert fetch(URL) == FILE


@pytest.mark.parametrize("goal", ["https://inside.example/", "https://metadata.example/", "https://six.example/",
                                  "http://example.org/", "file:///etc/passwd"])
def test_fetch_never_goes_inside(web, goal):
    web[URL] = Page(status=302, location=goal)
    web[goal] = Page(b"secret")
    with pytest.raises(BadLock):
        fetch(URL)


def test_fetch_stops_at_ten_megabytes(web):
    web[URL] = Page(b"x" * (10 * 1024 * 1024 + 1))
    with pytest.raises(BadLock, match="10 MB"):
        fetch(URL)


def test_fetch_stops_a_slow_server(web, monkeypatch):
    clock = iter(range(0, 10000, 40))
    monkeypatch.setattr(locks.time, "monotonic", lambda: next(clock))
    web[URL] = Page(b"x" * 300000)
    with pytest.raises(BadLock, match="60 seconds"):
        fetch(URL)


def test_fetch_gives_up_on_a_redirect_loop(web):
    web[URL] = Page(status=302, location=URL)
    with pytest.raises(BadLock, match="redirect"):
        fetch(URL)
