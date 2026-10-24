# 01: The serving store

**File:** `src/sentinel/serving/store.py`

## What it is
A single file, `data/serving/serving.duckdb`, holding what live scoring needs:

| Table | Rows (approx.) | Used for |
|---|---|---|
| `register` | 5.7 million | the latest snapshot: status, due dates, charges, SIC, names (search) |
| `register_previous` | 5.7 million | the snapshot before, for "office moved", "new charge" |
| `accounts_index` | 25 million | every filing since 2018, with each document's byte offset |
| `notices` | ~250 thousand | Gazette petitions and events |
| `bank_rate` | 258 | macro |

## How it works
**DuckDB** builds it straight from the Parquet lake *out of core*: it sorts 25 million rows
by company number while spilling to disk, so it runs inside a 2 GB memory limit. Sorted
data means each lookup skips almost every block of the file, so scoring a company reads a
few kilobytes and answers in milliseconds, with no database server to run.

The store holds **raw rows**. The API turns them into features with the exact Polars
functions training used ([ADR 0004](../../docs/adr/0004-no-feature-store.md)), so a model
can never see a feature computed differently from the one it learned on.

**Analogy:** a card index sorted by surname. To find one person you don't read the whole
drawer, you go straight to the right tab.

## How to run
```bash
uv run python -m sentinel.serving.store
```

## What you should see
`serving_store as_of=2026-10-01 register=5704712 accounts_index=… notices=…`
