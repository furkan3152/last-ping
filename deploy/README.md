# The validator on a server

The server fetches the public record, does what is missing and sends it back. It keeps nothing, so it can be thrown away and started
again somewhere else at any time.

It needs one secret and makes it up by itself. Its two keys come from that secret: the hotkey of the validator, and a key that may write
to the record's repository and nowhere else. The owner's coldkey is never on the server.

## Render, about 1 dollar a month

`deploy/render.yaml` describes our own three validators. For a single one copy this repository and keep only the first service in that file. (`deploy/site.yaml` is our website, no validator needs it.)

1. New > Blueprint, choose your repository, blueprint path `deploy/render.yaml`.
2. Press "Trigger Run" once and open the log. The first two lines are the address of the validator and the key for the record.
3. Record repository on GitHub: Settings > Deploy keys > Add deploy key, paste the key, tick "Allow write access".
4. Open the subnet with that address: `python tools/open_subnet.py --wallet owner --validator 5...`
5. Set `NETUID` in the environment of the job.

The job runs four times a day for about three minutes. It asks for 2 GB of memory because a locked file may use up to one.

Each run asks, scores and sends the record to GitHub first. Only then does it sign the fingerprint and the weights, and sends the record once more. So if the server dies in the middle, everything that stands on the chain
can already be looked up.

## Your own Linux machine with Docker

```bash
git clone https://github.com/furkan3152/last-ping && cd last-ping
docker build -t last-ping -f deploy/Dockerfile .
(umask 077; echo "SECRET=$(openssl rand -base64 32)" > secret.env)      # keep this file, it is both keys
docker run -d --name last-ping --restart unless-stopped --memory 2g --env-file secret.env \
  -e RECORD_REPO=git@github.com:YOU/YOUR-RECORD.git -e AUTHOR="Your name <you@example.org>" \
  -e NETWORK=test -e NETUID=... -e EVERY=6 last-ping
docker logs last-ping
```

Then steps 3 and 4 from above. A second validator registers the printed address with its own coldkey instead of opening a subnet, and puts some stake on it.

| Variable | What it does |
|---|---|
| `VALIDATOR=second` | another hotkey out of the same secret, for a second validator of the same owner |
| `RECORD_BRANCH=second` | keeps the record in this branch. It has to exist: start it as a copy of the record that you want to go on with |
| `JOB_OPTIONS=--exam-only` | only the exam, without the maps for silent buoys and for visitors of a page |

## If something goes wrong

- **A run failed.** The next one does what is missing. Nothing has to be repaired by hand.
- **The server is gone.** Start a new one with the same `SECRET`. With a new secret there is a new hotkey, which has to be registered.
- **No run for more than 16 hours.** The weights have lapsed and the miners earn nothing until the next run. A missed night still counts if the job runs again
  within 24 hours of its midnight. After that its fingerprint would be too late, and the night does not count.
