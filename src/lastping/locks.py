"""The lock: one line on the chain that ties a file to a miner before the exam starts."""

import dataclasses
import datetime as dt
import hashlib
import http.client
import ipaddress
import queue
import re
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from time import sleep as pause

from .config import DOWNLOAD_SECONDS, LOCK_PREFIX, MAX_FILE_BYTES, MAX_LOCK_BYTES


class BadLock(RuntimeError):
    """The text or the file behind it breaks a rule."""


class Broken(ConnectionError):
    """The server has said nothing about the file yet. Another try may do better."""


@dataclasses.dataclass(frozen=True)
class Lock:
    seal: str
    url: str


def seal(hotkey: str, file_sha256: str) -> str:
    return hashlib.sha256(f"{hotkey}:{file_sha256}".encode()).hexdigest()


def mark(night: dt.date, hotkey: str, value: str) -> str:
    """What a validator writes to the chain about a night. Sealed to its very hotkey, as a lock is, so nobody can write
    down the answers of another one."""
    return f"{LOCK_PREFIX}:{night}:{seal(hotkey, value)}"


def lock_text(hotkey: str, file_sha256: str, url: str) -> str:
    _check_url(url)
    text = f"{LOCK_PREFIX}:{seal(hotkey, file_sha256)}:{url}"
    parse(text)
    return text


def parse(text: str) -> Lock:
    if len(text.encode()) > MAX_LOCK_BYTES:
        raise BadLock(f"longer than {MAX_LOCK_BYTES} bytes")
    m = re.fullmatch(LOCK_PREFIX + r":([0-9a-f]{64}):(https://[!-~]+)", text)
    if not m:
        raise BadLock(f"not of the form {LOCK_PREFIX}:<seal>:<https url>")
    _check_url(m[2])
    return Lock(m[1], m[2])


def fits(lock: Lock, hotkey: str, body: bytes) -> bool:
    return lock.seal == seal(hotkey, hashlib.sha256(body).hexdigest())


# --- download -------------------------------------------------------------------------


def _check_url(url: str) -> str:
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError as e:
        raise BadLock(f"bad address: {e}") from None
    if u.scheme != "https" or not u.hostname or u.username is not None or port not in (None, 443):
        raise BadLock("only plain https addresses are allowed")
    return u.hostname


def _proxied() -> bool:
    return "https" in urllib.request.getproxies()


def _check_public(host: str) -> None:
    """Refuse names that lead into the validator's own network."""
    if _proxied():
        return                                  # the proxy looks the name up, not this machine
    try:
        found = {a[4][0].split("%")[0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as e:
        if e.errno == socket.EAI_AGAIN:
            raise Broken("the name server did not answer") from None
        raise BadLock(f"cannot find {host}: {e}") from None
    if not found or not all(ipaddress.ip_address(a).is_global for a in found):
        raise BadLock(f"{host} is not a public address")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a: object, **k: object) -> None:
        return None


def _open(url: str, timeout: float) -> http.client.HTTPResponse | urllib.error.HTTPError:
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        return opener.open(urllib.request.Request(url, headers={"User-Agent": "lastping"}), timeout=timeout)
    except urllib.error.HTTPError as e:
        return e


def fetch(url: str) -> bytes:
    """The bytes behind a lock, or BadLock. A stranger's server may do what it likes: this ends in time, with one of the
    two."""
    result: queue.SimpleQueue[bytes | BadLock] = queue.SimpleQueue()
    threading.Thread(target=lambda: result.put(_outcome(url)), daemon=True).start()
    try:
        body = result.get(timeout=DOWNLOAD_SECONDS)
    except queue.Empty:
        raise BadLock(f"the download took more than {DOWNLOAD_SECONDS} seconds") from None
    if isinstance(body, BadLock):
        raise body
    return body


def _outcome(url: str) -> bytes | BadLock:
    """What a server says counts at once. A connection that breaks off gets some more tries, because a file that is not
    there in time is void for ever."""
    for seconds in 1, 4, 10, None:
        try:
            return _download(url)
        except BadLock as why:
            return why
        except Exception as e:
            if seconds is None:
                return BadLock(f"download failed: {e if isinstance(e, Broken) else type(e).__name__}")
        pause(seconds)


def _download(url: str) -> bytes:
    """Every hop must be https and public."""
    for _ in range(6):
        _check_public(_check_url(url))
        with _open(url, 15) as page:
            if page.status in (301, 302, 303, 307, 308) and page.headers.get("Location"):
                url = urllib.parse.urljoin(url, page.headers["Location"])
                continue
            if page.status == 429 or page.status >= 500:
                raise Broken(f"the server answered {page.status}")
            if page.status != 200:
                raise BadLock(f"the server answered {page.status}")
            body = page.read(MAX_FILE_BYTES + 1)
            if len(body) > MAX_FILE_BYTES:
                raise BadLock(f"the file is larger than {MAX_FILE_BYTES >> 20} MB")
            if len(body) < int(page.headers.get("Content-Length") or 0) <= MAX_FILE_BYTES:
                raise Broken("the connection broke off")
            return body
    raise BadLock("too many redirects")
