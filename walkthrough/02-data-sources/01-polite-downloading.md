# 01: Downloading politely (and surviving interruptions)

**File:** `src/sentinel/ingest/http.py` · **Tests:** `tests/unit/test_ingest.py`

## What it is
One small HTTP client used for every download in the project. It makes sure we never hit a
public service harder than it asks, and that an interrupted multi-hour download picks up
where it stopped.

## Why it matters
These services (Companies House, the Gazette, the Bank of England, the Internet Archive) are
free public infrastructure. A careless crawler can slow them down for everyone, and many
publish rules in a `robots.txt` file. The Gazette, for instance, asks for **10 seconds
between requests**, which turns our label harvest into an overnight job. We accept that.

## How it works
| Feature | What it does |
|---|---|
| robots.txt | Checked once per site; disallowed paths are refused (we switched data sources rather than bypass the Bank of England's rules) |
| Crawl-delay | The host's requested delay, or our own per-host delay, whichever is longer |
| Retries | Back off and retry on 429/5xx; give up cleanly on 404 |
| Disk cache | Small responses (Gazette pages) are cached, so a re-run costs the server nothing |
| Atomic writes | Each cache file is written to a temporary name, then renamed. A crash (we had one: the disk filled up) can never leave half a file that later looks valid |
| Resumable downloads | Big files stream to `name.part`; after an interruption the client asks for `Range: bytes=<already-have>-` and continues |
| Range reads | "Give me bytes X to Y" for reading ZIP contents remotely (chunk 03) |

**Analogy:** a considerate library visitor who reads the house rules at the door, never
rushes the librarian, and bookmarks where they stopped reading.

## What went wrong, and what we changed
Mid-run, the D: drive filled up. Three jobs crashed. Nothing was lost:
- Gazette pages already fetched were cached, so the re-run resumed;
- the snapshot download restarted from its `.part` files;
- one cache file had been half-written, so cache writes became atomic and a clean-up script
  removed the damaged file.
The data lake then moved to a drive with room, linked back with a directory junction so no
paths changed.

## How to run
Nothing to run directly. Every `sentinel.ingest.*` module uses it.

## What you should see
In logs, `downloaded mb=391.1 …` for big files, occasional `http_retry` warnings, and
never more than one Gazette request per 10 seconds.
