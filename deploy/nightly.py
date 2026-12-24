"""The nightly job on a machine that keeps nothing: fetch the public record, do what is missing, send it back.

The machine needs one secret, SECRET, which the host can make up by itself. The validator's hotkey and the key
that may write to the record are derived from it. So no person ever sees or types a key. What others need to know,
the address and the public key, is printed at every start.
"""

import datetime as dt
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import time

import bittensor as bt
from bittensor.keyfiles import Keypair
from cryptography.hazmat.primitives import serialization as form
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

RECORD = pathlib.Path(os.environ.get("RECORD_DIR", "/tmp/record"))
GITHUB = "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl"


def part(name):
    """32 bytes for one purpose out of the one secret."""
    secret = os.environ.get("SECRET", "")
    if len(secret) < 32:
        sys.exit("SECRET is missing or shorter than 32 characters")
    return hashlib.blake2b(secret.encode(), person=name, digest_size=32).digest()


def hotkey():
    """The key that signs. A second validator can live from the same secret under a name of its own, VALIDATOR."""
    name = os.environ.get("VALIDATOR")
    return Keypair.create_from_seed(part(f"hotkey-{name}".encode() if name else b"hotkey"))


def write_keys():
    bt.Wallet(name="validator", hotkey="default").hotkey_file.set_keypair(hotkey(), encrypt=False, overwrite=True)
    key = Ed25519PrivateKey.from_private_bytes(part(b"record"))
    folder = pathlib.Path.home() / ".ssh"
    folder.mkdir(mode=0o700, exist_ok=True)
    (folder / "known_hosts").write_text(GITHUB + "\n")
    file = folder / "id_ed25519"
    file.touch(mode=0o600)
    file.write_bytes(key.private_bytes(form.Encoding.PEM, form.PrivateFormat.OpenSSH, form.NoEncryption()))
    public = key.public_key().public_bytes(form.Encoding.OpenSSH, form.PublicFormat.OpenSSH).decode()
    print(f"hotkey of this validator: {hotkey().ss58_address}\nkey that must be allowed to write to the record: {public} last-ping", flush=True)


def git(*words, tries=1, at=None, quiet=False):
    name, mail = os.environ.get("AUTHOR", "Last Ping <nightly@localhost>").rstrip(">").split(" <")
    who = {f"GIT_{role}_{what}": value for role in ("AUTHOR", "COMMITTER") for what, value in (("NAME", name), ("EMAIL", mail))}
    for attempt in range(tries):
        if subprocess.run(["git", "-C", str(at or RECORD), *words], env={**os.environ, **who},
                          stderr=subprocess.DEVNULL if quiet else None).returncode == 0:
            return True
        time.sleep(2 ** attempt * 5 if attempt + 1 < tries else 0)
    if quiet:
        return False
    raise RuntimeError(f"git {words[0]} failed")


def keep():
    """Commit whatever is new in the folder."""
    git("add", "--all")
    if not git("diff", "--cached", "--quiet", quiet=True):
        git("commit", "--quiet", "-m", f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC")


def join(tries=1):
    """Put our commits on top of what others have sent in the meantime."""
    try:
        git("pull", "--rebase", "--quiet", tries=tries)
    except RuntimeError:
        git("rebase", "--abort", quiet=True)
        raise


def ready():
    """Bring the folder up to date. What a killed pass left behind is kept. A folder that cannot be repaired is fetched again."""
    if (RECORD / ".git").exists():
        try:
            git("rebase", "--abort", quiet=True)
            keep()
            return join(tries=4)
        except RuntimeError as e:
            if not git("ls-remote", os.environ["RECORD_REPO"], "HEAD", at=".", quiet=True):
                raise                                           # no connection, so nothing is wrong with the folder
            print(f"{e}, the folder is fetched again", flush=True)
    new = RECORD.with_name(RECORD.name + ".new")                # takes the place of the old one only when it is complete
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)                                     # only what the job reads, not the history
    branch = ["--branch", os.environ["RECORD_BRANCH"]] if os.environ.get("RECORD_BRANCH") else []
    git("clone", "--quiet", "--depth", "1", "--filter=blob:none", "--sparse", *branch, os.environ["RECORD_REPO"], ".", tries=4, at=new)
    git("sparse-checkout", "set", "--no-cone", "/*", "!/rehearsal/", "!/training/", tries=4, at=new)
    shutil.rmtree(RECORD, ignore_errors=True)
    new.rename(RECORD)


def job(*more):
    netuid = os.environ.get("NETUID")
    chain = ["--network", os.environ.get("NETWORK", "test"), "--netuid", netuid, "--wallet", "validator"] if netuid else ["--no-chain"]
    options = os.environ.get("JOB_OPTIONS", "").split()
    return subprocess.run([sys.executable, "-m", "lastping.cli", "run", "--record", str(RECORD), *chain, *options, *more]).returncode


def send():
    """Publish the record."""
    keep()
    for attempt in range(5):
        try:
            join()
            return git("push", "--quiet")
        except RuntimeError:
            time.sleep(15 * (attempt + 1))
    raise RuntimeError("the record could not be sent, the next pass tries again")


def one_pass():
    """Everything is public before it is signed. If this machine is gone a moment later, the next one finds the same night and the same scores."""
    ready()
    git("push", "--dry-run", "--quiet", tries=4)                # no work for nothing: may this machine write to the record?
    if os.environ.get("NETUID"):
        job("--unsigned")
        send()
    done = job()
    send()
    return done


if __name__ == "__main__":
    write_keys()
    if sys.argv[1:] == ["keys"]:
        sys.exit()
    every = float(os.environ.get("EVERY", 0))
    while True:
        try:
            code = one_pass()
        except RuntimeError as e:
            print(f"error: {e}", flush=True)
            code = 1
        if not every:
            sys.exit(code)
        time.sleep(every * 3600)
