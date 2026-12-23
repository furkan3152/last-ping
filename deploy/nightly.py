"""The nightly job on a machine that keeps nothing: fetch the public record, do what is missing, send it back.

The machine needs one secret, SECRET, which the host can make up by itself. The validator's hotkey and the key
that may write to the record are derived from it. So no person ever sees or types a key. What others need to know,
the address and the public key, is printed at every start.
"""

import datetime as dt
import hashlib
import os
import pathlib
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


def write_keys():
    hotkey = Keypair.create_from_seed(part(b"hotkey"))
    bt.Wallet(name="validator", hotkey="default").hotkey_file.set_keypair(hotkey, encrypt=False, overwrite=True)
    key = Ed25519PrivateKey.from_private_bytes(part(b"record"))
    folder = pathlib.Path.home() / ".ssh"
    folder.mkdir(mode=0o700, exist_ok=True)
    (folder / "known_hosts").write_text(GITHUB + "\n")
    file = folder / "id_ed25519"
    file.touch(mode=0o600)
    file.write_bytes(key.private_bytes(form.Encoding.PEM, form.PrivateFormat.OpenSSH, form.NoEncryption()))
    public = key.public_key().public_bytes(form.Encoding.OpenSSH, form.PublicFormat.OpenSSH).decode()
    print(f"hotkey of this validator: {hotkey.ss58_address}\nkey that must be allowed to write to the record: {public} last-ping", flush=True)


def git(*words, tries=1):
    for attempt in range(tries):
        if subprocess.run(["git", "-C", str(RECORD), *words]).returncode == 0:
            return
        time.sleep(2 ** attempt * 5 if attempt + 1 < tries else 0)
    raise RuntimeError(f"git {words[0]} failed")


def one_pass():
    if (RECORD / ".git").exists():
        git("pull", "--rebase", "--quiet", tries=4)
    else:                                                       # only what the job reads, not the history
        RECORD.mkdir(parents=True, exist_ok=True)
        git("clone", "--quiet", "--depth", "1", "--filter=blob:none", "--sparse", os.environ["RECORD_REPO"], ".", tries=4)
        git("sparse-checkout", "set", "--no-cone", "/*", "!/rehearsal/", "!/training/")
    netuid = os.environ.get("NETUID")
    chain = ["--network", os.environ.get("NETWORK", "test"), "--netuid", netuid, "--wallet", "validator"] if netuid else ["--no-chain"]
    done = subprocess.run([sys.executable, "-m", "lastping.cli", "run", "--record", str(RECORD), *chain]).returncode
    git("add", "--all")
    if subprocess.run(["git", "-C", str(RECORD), "diff", "--cached", "--quiet"]).returncode:
        who = os.environ.get("AUTHOR", "Last Ping <nightly@localhost>")
        name, mail = who.rstrip(">").split(" <")
        git("-c", f"user.name={name}", "-c", f"user.email={mail}", "commit", "--quiet", "-m", f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC")
        for attempt in range(5):
            try:
                git("pull", "--rebase", "--quiet")
                git("push", "--quiet")
                break
            except RuntimeError:
                time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError("the record could not be sent, the next pass tries again")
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
            code = print(f"error: {e}", flush=True) or 1
        if not every:
            sys.exit(code)
        time.sleep(every * 3600)
