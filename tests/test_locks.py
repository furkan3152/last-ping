import contextlib
import hashlib
import io
import socket
import threading
import time

import pytest

from lastping import locks
from lastping.locks import BadLock, fetch, fits, lock_text, parse

ME, OTHER = "5F" + "a" * 46, "5G" + "b" * 46
OPEN = locks._open                          # the real one, most tests replace it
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


@pytest.fixture(autouse=True)
def pauses(monkeypatch):
    """The seconds between the tries, which no test waits for."""
    seen = []
    monkeypatch.setattr(locks, "pause", seen.append)
    return seen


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


def test_fetch_stops_at_the_largest_file_allowed(web):
    web[URL] = Page(b"x" * (10 * 1024 * 1024 + 1))
    with pytest.raises(BadLock, match="3 MB"):
        fetch(URL)


def test_fetch_gives_up_on_a_redirect_loop(web):
    web[URL] = Page(status=302, location=URL)
    with pytest.raises(BadLock, match="redirect"):
        fetch(URL)


@contextlib.contextmanager
def server(talk):
    """A real server on this machine that says to every caller whatever `talk` wants."""
    def run():
        with contextlib.suppress(OSError):
            while True:
                caller = door.accept()[0]
                with caller, contextlib.suppress(OSError):
                    caller.recv(4096)
                    talk(caller)

    with socket.create_server(("127.0.0.1", 0)) as door:
        threading.Thread(target=run, daemon=True).start()
        yield f"http://127.0.0.1:{door.getsockname()[1]}/"


def drip(caller):
    for _ in range(30):
        time.sleep(0.1)
        caller.sendall(b"x")


OK = b"HTTP/1.1 200 OK\r\n"


@pytest.mark.parametrize("talk", [
    lambda c: c.sendall(b"hello there\r\n\r\n"),
    lambda c: c.sendall(OK + b"Transfer-Encoding: chunked\r\n\r\nzz\r\nabc\r\n"),
    lambda c: c.sendall(OK + b"Transfer-Encoding: chunked\r\n\r\nff\r\nabc"),
    lambda c: c.sendall(OK + b"X: " + b"a" * 70000 + b"\r\n\r\n"),
    lambda c: c.sendall(OK + b"X: a\r\n" * 200 + b"\r\n"),
    lambda c: None], ids=["no http", "bad chunk", "half a chunk", "endless header", "too many headers", "hangs up"])
def test_a_rude_server_costs_one_file_and_not_the_night(monkeypatch, talk):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(locks, "_check_public", lambda host: None)
    with server(talk) as here:
        monkeypatch.setattr(locks, "_open", lambda url, timeout: OPEN(here, timeout))
        with pytest.raises(BadLock, match="download failed"):
            fetch(URL)


@pytest.mark.parametrize("start", [OK, OK + b"Content-Length: 1000\r\n\r\n"], ids=["headers", "body"])
def test_a_server_that_speaks_one_letter_at_a_time_is_left_alone(monkeypatch, start):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(locks, "_check_public", lambda host: None)
    monkeypatch.setattr(locks, "DOWNLOAD_SECONDS", 0.5)
    with server(lambda c: (c.sendall(start), drip(c))) as here:
        monkeypatch.setattr(locks, "_open", lambda url, timeout: OPEN(here, timeout))
        begin = time.monotonic()
        with pytest.raises(BadLock, match="took more than"):
            fetch(URL)
        assert time.monotonic() - begin < 1.5


def cut(page):
    page.headers["Content-Length"] = str(len(FILE) + 1)
    return page


@pytest.mark.parametrize("first, why", [
    (lambda: Page(status=503), "the server answered 503"), (lambda: Page(status=429), "the server answered 429"), (lambda: cut(Page(FILE)), "the connection broke off"),
    (lambda: contextlib.suppress().missing, "AttributeError")], ids=["busy", "too many", "cut off", "an error"])
def test_a_server_that_says_nothing_about_the_file_is_asked_again(web, pauses, first, why):
    """A file that is not there in time is void for ever, so one bad second may not cost a miner the place."""
    answers = [first, lambda: Page(FILE)]
    locks._open = lambda url, timeout: answers.pop(0)()
    assert fetch(URL) == FILE and len(pauses) == 1
    locks._open = lambda url, timeout: first()
    with pytest.raises(BadLock, match=f"download failed: {why}"):
        fetch(URL)
    assert len(pauses) == 1 + 3


def test_a_name_server_that_does_not_answer_is_asked_again(web, pauses, monkeypatch):
    real, answers = locks.socket.getaddrinfo, [socket.gaierror(socket.EAI_AGAIN, "try again")]

    def ask(*a, **k):
        if answers:
            raise answers.pop()
        return real(*a, **k)

    monkeypatch.setattr(locks.socket, "getaddrinfo", ask)
    web[URL] = Page(FILE)
    assert fetch(URL) == FILE and len(pauses) == 1


def test_a_clear_answer_counts_at_once(web, pauses):
    web[URL] = Page(status=404)
    with pytest.raises(BadLock, match="the server answered 404"):
        fetch(URL)
    assert pauses == []


def test_a_name_that_no_computer_can_look_up(monkeypatch):
    monkeypatch.setattr(locks, "_proxied", lambda: False)
    with pytest.raises(BadLock):
        fetch("https://" + "x" * 80 + ".example.org/")
