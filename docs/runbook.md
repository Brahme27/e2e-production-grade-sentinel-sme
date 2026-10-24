# Sentinel-SME runbook

For whoever operates the service. What runs when, how to check it is healthy, and what to do
when an alert fires. Thresholds and owners are in [monitoring-plan.md](monitoring-plan.md).

## What runs, and when

| Job | Command (worker image) | Schedule (UTC) | Takes | Writes |
|---|---|---|---|---|
| Ingest | `python -m sentinel.flows ingest` | 3rd of month, 02:00 | hours (the Gazette asks for a 10 s crawl delay) | `data/bronze/` |
| Serving refresh | `python -m sentinel.flows serving` | 4th, 06:00 | minutes | `data/serving/serving.duckdb` (previous kept as `.prev`) |
| Monitor | `python -m sentinel.flows monitor` | 5th, 08:00 | minutes | `reports/monitoring/{drift,backtest}.json`, `drift.html` |
| Portfolio rescoring | `python -m sentinel.flows batch` | Mondays, 07:00 | depends on book size (first scores fetch accounts live) | runs, scores, alerts in the database |
| Dataset rebuild | `python -m sentinel.flows dataset` | on demand | hours (≈160k accounts documents) | `data/silver`, `data/gold` |
| Retrain | `python -m sentinel.flows train` | on demand (policy: monitoring-plan.md) | about an hour on a laptop CPU | `reports/model_comparison.json`, `artifacts/model/bundle.joblib` if promoted |

Locally, `docker compose --profile scheduler up -d` runs these schedules in the `worker`
container. On AWS, EventBridge Scheduler starts a one-off worker task with the command above.

## Health checks

```bash
curl -s localhost:8000/health                  # process alive: {"status":"ok"}
curl -s localhost:8000/ready                   # model and store loaded: champion and data_as_of
curl -s localhost:8000/metrics | grep sentinel_ # request, score and memo counters
```

- `/ready` returns **503** → the model bundle or serving store is missing or unreadable. See
  "API not ready" below.
- `data_as_of` older than 45 days → the monthly ingest or serving refresh failed.

## Incidents

### API not ready (503 on `/ready`)
1. `docker compose logs api | tail -50` (AWS: the ECS service log group). Look for
   `scorer_unavailable`.
2. Check that the files exist: `artifacts/model/bundle.joblib` and
   `data/serving/serving.duckdb`.
3. Missing store: run `python -m sentinel.flows serving`. Missing model: restore the
   previous bundle (below) or run `train`.
4. Restart the API: `docker compose restart api`.

### Scoring latency high (`ScoringLatencyHigh`)
Usually Companies House's document server is slow: the first score for a company fetches its
latest accounts live.
1. Check reachability: `curl -sI https://download.companieshouse.gov.uk/`.
2. Cached companies are unaffected. A failed fetch is logged as `live_document_failed` and
   the company is still scored, from register, filing and Gazette features only (the
   response shows `has_financials: false`).

### Critical share jump (`CriticalShareJump`)
Almost always a data fault, not a wave of insolvencies.
1. Compare `data_as_of` with the last known good refresh.
2. Roll back the serving store: each refresh keeps the store it replaced as
   `data/serving/serving.duckdb.prev`. Copy it back over `serving.duckdb` and restart the
   API.
3. Re-run `serving` after fixing the upstream file.

### Memo faithfulness low (`MemoFaithfulnessLow`)
The LLM is writing numbers the checker cannot match to the fact sheet.
1. Look at recent flagged memos (`status: "flagged"`, `problems` field).
2. If the provider changed models, pin the previous one in `configs/litellm.yaml`.
3. Memos can be switched off without touching scoring: unset `SENTINEL_GROQ_API_KEY`. The
   memo endpoint then returns `status: "unavailable"` and the console says so.

### Monitoring alerts (drift, Gini, calibration, coverage)
Read `reports/monitoring/backtest.json` (`alerts` lists what fired) and `drift.html`.
- **Drift only:** check whether a source changed format (SIC codes, register columns)
  before assuming the economy shifted.
- **Calibration ratio out of range:** recalibrate. Retrain with the latest matured landmark
  as validation (edit `configs/` landmarks), and let the promotion gate decide.
- **Coverage below 85%:** same as calibration. Conformal thresholds are refitted on
  validation.
- **Gini drop:** model review. Retrain, compare, and record the decision in
  `docs/validation-report.md`.

## Rolling back a model
Each promoted bundle is logged to MLflow with its metrics.
1. `docker compose --profile mlflow up -d`, open http://localhost:5000, and find the
   previous champion run (experiment `sentinel-pd-12m`; only runs whose bundle was promoted
   carry a `bundle.joblib` artifact).
2. Download its `bundle.joblib` artifact over `artifacts/model/bundle.joblib`.
3. Restore the matching `reports/model_comparison.json` from git
   (`git checkout <commit> -- reports/model_comparison.json`). The promotion gate compares
   against this file.
4. `docker compose restart api`, then check that `/ready` shows the expected champion.

## Secrets
| Secret | Where | Rotation |
|---|---|---|
| `SENTINEL_API_KEY` | `.env` locally; Secrets Manager on AWS | rotate, then restart the API and the console (the console's BFF holds it) |
| `SENTINEL_GROQ_API_KEY` | same | rotate in the Groq console; optional (memos only) |
| `SENTINEL_ALERT_WEBHOOK_URL` | same | optional |
| Database password | `POSTGRES_PASSWORD` locally; an RDS-managed secret on AWS | AWS rotates it; the app rebuilds its URL at start-up |

Never paste secret values into issues, logs or commits. A gitleaks pre-commit hook and CI job
block the obvious cases.

## Backups
- **Database** (watchlists, runs, scores, alerts): RDS automated backups (7 days) on AWS.
  Locally: `docker compose exec postgres pg_dump -U sentinel sentinel > backup.sql`.
- **Data lake:** fully re-creatable from public sources (`uv run poe ingest && uv run poe dataset`),
  but that takes a night. On AWS, EFS is backed up daily by AWS Backup, and the worker role can write to a
  versioned S3 bucket for archive copies (no job copies to it yet).
- **Model:** MLflow keeps every bundle. `reports/` is in git.
