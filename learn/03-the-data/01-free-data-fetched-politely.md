[Sentinel-SME guide](../README.md) › Part 3: The data

# 3.1 Free data, fetched politely

Our workshop is ready, with the safety nets from [the last
chapter](../02-setting-up-the-workshop/04-safety-nets.md) in place. Now we need data, and this
project sets itself a strict rule: **only free public sources that anyone can download without an
account or a key**. If you clone the project, you can rebuild every table from scratch.

## Four free sources

Everything Sentinel-SME knows comes from four places:

| Source | What it gives us |
|---|---|
| Companies House register snapshots | Each company's status, age, industry, address, due dates and secured loans, as of a date |
| Companies House accounts archives | Who filed accounts, for which year-end and in which month, plus the documents themselves |
| The Gazette | Official insolvency notices, with dates |
| Bank of England | The history of Bank Rate, the UK's base interest rate |

We'll meet each one properly in the next chapters. First, a question that matters before any of
them: how do we download from someone else's server without being a nuisance?

## Being a good guest

These services are free public infrastructure. A careless program that fires thousands of
requests a minute can slow them down for everyone. So every download in the project goes through
one small, well-behaved client, built on **httpx**, a modern Python library for talking to web
servers (the older favourite, requests, does a similar job). Our client follows the house rules:

- **robots.txt.** Many websites publish a file called `robots.txt` that tells automated programs
  what they may fetch and how fast. Our client reads it once per site and refuses anything it
  disallows. When the Bank of England's data download page turned out to be off-limits to robots,
  we didn't sneak past it: we used its public Bank Rate history page instead.
- **Crawl delay.** The Gazette asks robots to wait **10 seconds between requests**. We wait. That
  turns our harvest of insolvency notices into an overnight job, and we accept that.
- **Retries with patience.** If a server says "too many requests" or has a hiccup, the client
  waits a little longer each time and tries again. A page that doesn't exist is given up cleanly.
- **A memory of what it has fetched.** Small responses are saved on disk, so running the job again
  costs the server nothing.
- **Bookmarks.** Big files are written to a temporary `.part` file. If the download stops, the
  client asks the server for "the rest of the file from byte so-and-so" and carries on.

Think of a considerate visitor to a library: they read the house rules at the door, never rush
the librarian, and put a bookmark in where they stopped reading.

## No keys, by design

The original plan used the official Companies House API, which needs a free key and allows 600
requests every five minutes. Two problems showed up. Asking one company at a time for its history
scales badly (dating the failures of about 100,000 companies would take around 14 hours of API
time), and nothing would work for a reader who clones the project without a key. So we switched to
the bulk files that Companies House publishes for everyone. The decision is written down in a short
**architecture decision record** (ADR): a one-page note of what we decided, why, and what it costs,
so nobody has to guess a year later.

> **A bump on the road:** halfway through the downloads, the laptop's D: drive filled up and three
> jobs crashed at once. Nothing was lost. The notices already fetched were saved, so the rerun
> picked up where it stopped, and the big files resumed from their `.part` bookmarks. One saved file
> had been cut off mid-write, though, so we changed how files are saved: each one is now written
> under a temporary name and renamed only when complete, so a crash can never leave half a file
> that later looks real. The data then moved to a bigger drive, linked back to the old path so no
> code had to change. The lesson: assume every long job will be interrupted, and make stopping and
> restarting safe.

## Where it all lands

Downloads land in a `data/` folder that Git ignores. The first layer, `raw/`, holds the bytes
exactly as they arrived. The next, `bronze/`, holds the same information turned into tidy tables,
with nothing worked out yet. We'll add two more layers in Part 5.

> **Try it:** run `uv run poe ingest` to download every source. Be warned: it takes **hours**,
> mostly because of the Gazette's 10-second delay (the notices alone take a night). You can stop it
> at any time and run it again; it resumes where it left off. In the log you'll see lines such as
> `downloaded mb=…` for big files and, now and then, a polite `http_retry`.

*Want the details? See `walkthrough/02-data-sources/01-polite-downloading.md`,
`docs/adr/0001-public-data-without-api-keys.md`, and `src/sentinel/ingest/http.py`.*

So far: we have a rule (free and keyless), four sources, and a downloader that is polite and
crash-proof. Next, we look at the richest source, the company register, and a clever trick for
reading a 4 GB file without downloading it.

**Next →** [3.2 Snapshots and a clever index](02-snapshots-and-a-clever-index.md)
