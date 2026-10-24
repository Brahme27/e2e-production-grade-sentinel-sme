# Phase 13: Docker ("the whole stack on one laptop")

**Files:** `Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `deploy/monitoring/`

## What it is
One command starts what would run in the cloud:

```
browser ─> console (Next.js, :3000) ─> API (FastAPI, :8000) ─> Postgres (watchlists, runs)
                                         │
                       ./data (serving.duckdb, document cache), ./artifacts (model), ./reports
```

Optional profiles add more:

| Profile | Adds | Port |
|---|---|---|
| (default) | postgres, api, frontend | 8000, 3000 |
| `scheduler` | worker running the Prefect schedules (weekly rescoring, monthly refresh) | – |
| `mlflow` | MLflow UI over every training run | 5000 |
| `monitoring` | Prometheus (scrapes `/metrics`, alert rules) and Grafana (dashboard) | 9090, 3001 |

## Why it matters
"It works on my machine" is not a deployment. The same images run in ECS on AWS (phase 14),
so testing them locally tests what would ship.

**Analogy:** a dress rehearsal on the real stage, in costume, before opening night.

## How it works
- **Two Python images from one Dockerfile** (multi-stage builds):
  - `api`: only the serving libraries (LightGBM, EBM, lifelines, DuckDB). No Optuna,
    MLflow or Prefect, so it stays small and has less to patch.
  - `worker`: adds the training and orchestration libraries.
  - Both run as a non-root user. The api image has a health check on `/health`.
- **Data is mounted, not baked in.** The multi-gigabyte lake, the model bundle and the reports are
  volumes, so retraining never needs an image rebuild. `SENTINEL_HOST_DATA` points Docker
  at the real data folder when `./data` is a Windows junction (Docker cannot follow those).
- **Memory limits** on every service (`mem_limit`) keep the whole stack inside an 8 GB laptop.
- **Readiness:** `/ready` returns 503 until the serving store and model load, and the
  console waits for the API to report healthy before starting.

## How to run
```bash
uv run poe dataset && uv run poe train && uv run python -m sentinel.serving.store   # once, on the host
export SENTINEL_HOST_DATA=C:/Users/you/sentinel-sme-data   # only if ./data is a junction
docker compose up -d --build
curl http://localhost:8000/ready
open http://localhost:3000
uv run python -m sentinel.loadgen -n 200 -c 8 --api-key "$SENTINEL_API_KEY"   # latency test
docker compose down
```

## What you should see
`docker compose ps` shows postgres, api and frontend as healthy. `/ready` returns
`{"status":"ready", ...}`. The console at http://localhost:3000 lets you search for a
company, score it and build a watchlist.
