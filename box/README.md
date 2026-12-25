# The box

Every locked file needs an address on the web. Miners who have none can use this box: one small program, [`worker.js`](worker.js), on the free plan of Cloudflare. A file stands at

    https://<box>/f/<name>/<first 16 letters of its seal>.onnx

`<name>` is what the miner calls itself, 2 to 24 of `a-z`, `0-9` and `-`. The address is known before the file is anywhere, so it can be written into the lock. The miner's side is
[`site/js/mine/box.js`](../site/js/mine/box.js).

## What it takes

A file comes with `PUT`, its bytes as the body, `content-length`, and the address of the hotkey in the header `x-hotkey`. The box asks two public nodes of the chain. It keeps the file only if the newest lock of this
hotkey holds this very address and a seal that fits these bytes. Only registered hotkeys can write a lock, each has one at a time, and a new one is another transaction. So the box needs no accounts and no passwords, and there
is no cheaper way to store something here.

| Answer | What it means |
|---|---|
| 201, 200 | the file is kept, or the very same file was here already |
| 409 | the newest lock of this hotkey on the chain is not this one, mostly because it is not there yet. Come back after `retry-after` seconds. If a newer lock has replaced it, the file has to be locked again |
| 503 | no public node answers, or the box cannot store anything right now. The same |
| 400 | no hotkey in the header, or more or fewer bytes than announced |
| 411, 413 | no `content-length`, or more than 3 MB |
| 415 | not an ONNX file. The box only checks that the outer parts of the format fill the file exactly, with a version and a network among them. The validators look inside |
| 422 | this file of this hotkey belongs to another address, or another file is there |

Every refusal says why: `{ "error": "..." }`. Nothing can be changed or deleted through the web.

## Can the box cheat a miner?

- **It cannot take the file for itself.** The lock stands on the chain before the box sees the first byte, and a copy that comes later earns nothing.
- **It cannot swap the file.** Every validator compares the bytes with the seal in the lock. The miner's side also fetches the file back and compares it.
- **It can be out of order, or hide a file.** A file that no validator could fetch before 06:00 UTC of the next day is void, and the miner has to lock it again. Any other https address will do then, and a box of your own as well.
- **It writes down no more than the web can see.** It stores the file, its address with the name that the miner has chosen, and its seal. No IP address and no hotkey. So several computers behind one connection are nothing special
  to it. Cloudflare carries the box and sees who connects to it, as with every website there.

## A box of your own

You need an account at Cloudflare, a free one will do, and Node 22. In this folder:

```bash
npx wrangler@4 login
npx wrangler@4 kv namespace create FILES           # prints an id
```

Write this into a new file `wrangler.toml`, with your id:

```toml
name = "my-box"
main = "worker.js"
compatibility_date = "2026-12-17"
workers_dev = true

[[kv_namespaces]]
binding = "FILES"
id = "0123456789abcdef0123456789abcdef"

[vars]
NETUID = "775"

[observability]
enabled = false
```

```bash
npx wrangler@4 deploy                              # prints the address
```

| Setting | What it is |
|---|---|
| `FILES` | the KV namespace that keeps the files |
| `NETUID` | the subnet whose locks count. 775 without it |
| `HOST` | the hosts that may stand in the locks, with a space between them, for example `box.lastping.org lastping.pages.dev`. Without it that is the host that was asked. Set it if the box can be reached under several |
| `observability` | switched off, so that Cloudflare keeps no log of the requests for you |

In a Pages project the same file is called `_worker.js`, and the settings are the same. The compatibility date has to be 2024-05-13 or later, or the box takes no file. Choose "Fail closed" there: when the free requests of a
day are used up, everybody gets an error. With "Fail open" Cloudflare would answer in the place of the box, without knowing its files.

## Its limits

- The free plan has room for 1 GB, about 300 files of the largest size. One registered hotkey could fill it within a day, with a transaction for each file. It takes 1,000 new files and 100,000 requests a day, and anybody can use
  the requests up.
- A new file can take a minute until it is seen everywhere, because Cloudflare remembers for a while that it was missing. So do not wait until the last minute before 06:00 UTC.
- Some internet providers close every address under `pages.dev`, because of what others keep there. On 25 December 2026 we asked twelve computers in Turkey: none of the three home lines of Türk Telekom opened
  `lastping.pages.dev`, and all five home lines of other providers did. So ours has an address of its own as well, `box.lastping.org`. Leave "Bot Fight Mode" off for such a domain: the validators are programs, and it may keep them
  from the files.
  The page and the console of the miner ask the box first and lock nothing while they cannot reach it. If you do it by hand, open `https://<box>/` before you write a lock. If the box itself answers that there is nothing
  here, you can reach it.
- The box never deletes. Its owner can, in the dashboard of Cloudflare. A file has to stay as long as its lock is the newest one of its hotkey, because every new validator asks for it, and two days longer, because the
  validators go by the locks that stood at midnight. One that was out of order asks even later, so a few weeks are better. Every lock holds the address of its file, so the two are easy to compare.
