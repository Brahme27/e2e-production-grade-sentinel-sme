# 01: Flows and schedules

**File:** `src/sentinel/flows.py` · **Tests:** `tests/unit/test_monitoring.py`

## What it is
The pipeline as named, scheduled jobs (**Prefect** flows):

| Flow | When | What it does |
|---|---|---|
| `ingest-public-data` | 3rd of each month | new register snapshot, accounts index, Gazette notices, Bank Rate (retries twice) |
| `refresh-serving-store` | 4th | rebuild `serving.duckdb` so live scores use the new data |
| `batch-score-portfolios` | Mondays | rescore every watchlist; post 2+ band jumps to Slack/Teams |
| `monitor` | 5th | drift report and realised-performance backtest |
| `build-dataset`, `train-and-register` | on demand | a person decides when to retrain |

Each flow is a thin wrapper around a plain, unit-tested function. Prefect adds the schedule,
retries, run history and a UI. Locally, `python -m sentinel.flows serve` (or the
`scheduler` Docker profile) runs them; on AWS, **EventBridge Scheduler** starts the same
worker image with a different command for each job, so nothing runs (or costs) between
jobs.

**Analogy:** a kitchen's prep list: what happens every morning, every Monday, every month,
and which jobs only the head chef starts.

## Why retraining is not automatic
An automatically retrained credit model can quietly learn from a broken data month. Here
retraining is a decision triggered by the monitoring thresholds, and a new model must pass
the promotion gate (chunk 03).

## How to run
```bash
uv run python -m sentinel.flows batch    # one job, now
uv run python -m sentinel.flows serve    # all schedules
```
