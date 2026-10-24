# Phase 02: Data sources ("everything is free, and nothing needs a key")

Sentinel-SME is built only from public sources that anyone can download without an account.
This phase explains each one, how it is fetched politely, and the numbers involved.

| Chunk | What happens |
|---|---|
| [01-polite-downloading.md](01-polite-downloading.md) | robots.txt, crawl delays, retries, resumable downloads |
| [02-register-snapshots.md](02-register-snapshots.md) | 11 copies of the whole company register, 2020–2026 |
| [03-accounts-index.md](03-accounts-index.md) | Reading a 4 GB ZIP's table of contents without downloading it |
| [04-the-gazette.md](04-the-gazette.md) | Official insolvency notices, the source of our labels |

## The sources at a glance (real numbers from this build)
| Source | What it gives us | Volume |
|---|---|---|
| Companies House register snapshots (Internet Archive + Companies House) | Status, due dates, charges, industry, address, **as of each date** | 11 snapshots, 4.5–5.7 million companies each |
| Companies House accounts archives (index only) | Who filed accounts, for which year-end, in which month | 82 months (May 2018–Feb 2025), **21.75 million filings** by 5.48 million companies |
| Companies House accounts archives (documents) | Balance-sheet figures | Fetched only for sampled companies (~8 KB each, compressed) |
| The Gazette | Insolvency appointments, winding-up orders and petitions, with dates | ~250,000 notices, 2019–2026 |
| Bank of England | Bank Rate history | 258 rate changes since 1975 |

## Reproduce this phase
```bash
uv run poe ingest   # hours: the Gazette asks for 10 seconds between requests
```
Data lands in `data/` (git-ignored): `raw/` exactly as downloaded, `bronze/` as tables.
