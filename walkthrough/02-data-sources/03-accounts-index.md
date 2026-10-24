# 03: Reading a 4 GB ZIP's table of contents without downloading it

**Files:** `src/sentinel/ingest/remote_zip.py`, `src/sentinel/ingest/accounts_index.py`

## What it is
Companies House publishes one ZIP a month containing every electronically filed set of
accounts, 2–4 GB each. We need two things from them:
1. **for every company**, *when* it filed accounts and *for which year-end* (to measure late
   filing, the strongest warning sign for small firms);
2. **for a sample of companies**, the actual numbers in one document.

Downloading 82 archives would be about 250 GB. Instead, we read only what we need.

## How it works
A ZIP file keeps its **table of contents (the "central directory") at the end**, listing
every file's name, size and exact byte position. Web servers can send just part of a file
when asked (an HTTP *range request*: "give me bytes 2,301,000,000 to 2,330,000,000"). So:

1. Ask for the file's length, then for its last few kilobytes to find the table of contents.
2. Download only the table of contents (~30 MB for a 2.3 GB archive).
3. Each file name looks like `Prod224_1666_00000452_20230430.html`: the **company number**
   (00000452) and the **balance-sheet date** (30 April 2023). The month of the archive is
   when it was filed. That alone gives filing behaviour for every company.
4. Later, any single document can be fetched with **one** range request from its stored
   byte offset: about 8 KB instead of 2.3 GB.

**Analogy:** instead of buying the whole encyclopaedia to find one article, you photocopy
the index at the back, then ask the librarian for page 4,512 only.

## Real numbers
- 82 months indexed, **21,752,626 filings** by **5,481,028 companies**, 343 MB as Parquet.
- 99.7% are iXBRL web pages; the rest are older pure XBRL files.
- From January 2025 the files moved from `/archive/` to the site root; the URL rule lives
  in `configs/sources.yaml`.

## A subtlety: filings are dated to the month
The archive tells us the *month* of filing, not the day. Lateness is therefore judged by
month (filed after the month containing the deadline), not by day counts, which would
wrongly flag a company filing on the last day as late. Features treat a filing as known
only from the **end** of its month: a conservative choice that can never leak the future.

## How to run
```bash
uv run python -m sentinel.ingest.accounts_index   # ~45 min; resumes month by month
```

## What you should see
One `accounts_month` log line per month (e.g. `filings=487794 month=2024-12`) and files
`data/bronze/accounts_index/month=YYYY-MM.parquet`.
