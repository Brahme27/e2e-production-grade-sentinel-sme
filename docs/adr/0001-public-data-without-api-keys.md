# ADR 0001: Build the dataset from bulk public files, with no API key

**Status:** accepted · **Date:** 2026-10-24

## Context
The plan assumed the Companies House REST API (free key, 600 requests per 5 minutes) for
insolvency dates, officers and charges. That needs a key the project owner has to request,
and per-company calls scale badly: dating events for ~100k companies is ~14 hours of API
time, and nothing works for a reader who clones the repository without a key.

## Decision
Use only bulk, keyless public sources:

| Need | Source | How |
|---|---|---|
| Point-in-time company state | Companies House *Basic Company Data* snapshots | Current file from Companies House; 10 historic snapshots (2020–2026) from the Internet Archive, byte-for-byte copies of the official files |
| Insolvency events and dates | **The Gazette** corporate-insolvency notices | Event-defining categories only, at the 10-second crawl delay its robots.txt asks for |
| Filing behaviour (all companies) | *Accounts Data Product* monthly archives | Read only each archive's ZIP index via HTTP range requests (~30 MB of a 2–4 GB file) |
| Financial statements | The same archives | Fetch single documents by byte offset, for sampled companies only |
| Macro | Bank of England Bank Rate history page | The IADB CSV endpoint is disallowed by robots.txt, so it is not used |

The Companies House API stays as an *optional* enrichment (officers, exact case dates),
tested with a fake key and switched on only if a key is configured.

## Consequences
- Anyone can rebuild the dataset from scratch, with no credentials.
- Dissolution dates are known only to within the gap between snapshots (1–9 months);
  insolvency dates are Gazette *publication* dates, usually days after the appointment.
  Both are documented in ADR 0002 and tested for sensitivity.
- Historic snapshots depend on the Internet Archive. The URLs and timestamps are pinned in
  `configs/sources.yaml`, and each file is converted to Parquet once.
- About 25% of small-company accounts are filed on paper, so they have no iXBRL. Those
  companies get filing-behaviour and register features but no financial ratios; a
  missingness flag records this.
