# 03: Building it on a laptop with 8 GB of RAM

**File:** `src/sentinel/dataset.py`

## What happened
The first full run **crashed out of memory**: Polars tried to hold 4.5 million companies × 60
columns, plus a sorted 21-million-row filing history, at once. The machine also runs a
browser, an editor and (until we stopped it) Docker's virtual machine. Then the document
fetcher crashed decompressing one giant set of group accounts. Here is how it now runs
comfortably.

## The fixes
| Problem | Fix |
|---|---|
| Whole landmark in memory | Process each landmark in **11 buckets** by the company number's last digit (plus a catch-all). Every join and aggregation touches a tenth of the data; each bucket is written as its own Parquet part, so a stopped run resumes |
| Re-deriving filing history per landmark | Precompute one slim `filings.parquet` once; de-duplicate amended filings per bucket, where it is small |
| Collecting before writing | Stream to disk where possible |
| Polars using every core | `POLARS_MAX_THREADS=4` for pipeline runs (set by the `poe` tasks); fewer threads means fewer parallel buffers |
| A 40 MB document crashing the fetcher | Skip documents over 15 MB (large groups, outside SME scope); treat a memory error as a per-document failure, not a crash |
| Docker Desktop holding ~2 GB | Stopped during data builds; started again for the Docker phase |
| The disk filled up mid-download | The data lake moved to a bigger drive, linked back with a directory junction so no path changed |

**Analogy:** moving house with a small van. You don't fail the move, you take more trips,
label every box, and keep a list of what has already gone.

## The stages
```
population  every at-risk company at every landmark  →  silver/population/landmark=*/part-*.parquet
sample      stratified, weighted                      →  silver/sample.parquet
financials  fetch + parse ~160k documents             →  bronze/financials/part-*.parquet
gold        join, ratios, time split                  →  gold/observations.parquet
```
Each stage caches its output and can be re-run on its own.

## How to run
```bash
uv run poe dataset
```
