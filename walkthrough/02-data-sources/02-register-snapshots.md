# 02: Eleven snapshots of the company register

**File:** `src/sentinel/ingest/register.py` · **Config:** `configs/sources.yaml`

## What it is
Companies House publishes a monthly file listing **every** company: status, incorporation
date, industry (SIC) code, registered postcode, when its accounts and confirmation statement
are due, and how many loans are secured on its assets ("charges"). It only keeps the latest
file online, but the **Internet Archive** saved earlier ones byte-for-byte. We use 11:

| Snapshot | Companies | Role |
|---|---|---|
| 2020-05-01 | 4,537,824 | exits and register changes only (too little filing history: see phase 04) |
| 2021-02-01 | 4,842,242 | exits and register changes only (same reason) |
| 2021-10-01 | 4,984,361 | landmark (train) |
| 2022-03-01 | 5,039,254 | landmark (train) |
| 2022-10-12 | 5,166,124 | landmark (train) |
| 2023-08-01 | 5,381,225 | landmark (validation) |
| 2024-05-01 | 5,611,649 | landmark (test) |
| 2025-03-01 | 5,626,630 | landmark (test) |
| 2026-01-01 | 5,667,074 | outcome only |
| 2026-07-01 | 5,734,780 | outcome only |
| 2026-10-01 | 5,704,712 | outcome only (latest, from Companies House directly) |

## Why snapshots matter so much
"Accounts overdue" in today's file says nothing about May 2024. Using the snapshot dated
**on** each observation date makes register features point-in-time correct by construction
(ADR 0003). Comparing consecutive snapshots also shows *when* a company left the register
(dissolution, the competing outcome) and when its status turned to "Liquidation".

## How it works
1. Download the ~470 MB ZIP (resumable; three at a time).
2. Stream its ~2.5 GB CSV to disk, then convert it lazily with Polars to Parquet (~150 MB),
   keeping 24 columns and typing dates and numbers. The CSV is never loaded into memory.
3. Delete the ZIP and the CSV: the Parquet file is the durable copy.

**Analogy:** the register is a class photo taken every few months. Comparing photos shows
who joined, who left, and who started looking unwell.

## A labelling trap found here
The register's "Liquidation" status does not say *which kind*. A **members'** voluntary
liquidation is a solvent company being wound up tidily; a **creditors'** one is insolvency.
Counting both as failure would mislabel thousands of healthy closures, so the Gazette's
members' liquidation notices are also harvested (chunk 04) to tell them apart.

## How to run
```bash
uv run python -m sentinel.ingest.register            # all snapshots
uv run python -m sentinel.ingest.register --only 2024-05-01
```

## What you should see
`register_snapshot rows=5611649 …` per snapshot, and
`data/bronze/register/snapshot=YYYY-MM-DD.parquet`.
