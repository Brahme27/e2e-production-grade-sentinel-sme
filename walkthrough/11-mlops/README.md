# Phase 11: MLOps ("keep it working after launch day")

| Chunk | What happens |
|---|---|
| [01-flows-and-schedules.md](01-flows-and-schedules.md) | Prefect flows: monthly data refresh, weekly rescoring with alerts |
| [02-monitoring.md](02-monitoring.md) | Drift (PSI + Evidently), realised-performance backtests, Prometheus alerts |
| [03-registry-and-promotion.md](03-registry-and-promotion.md) | MLflow runs and the gate a new model must pass |

Plans and thresholds: [docs/monitoring-plan.md](../../docs/monitoring-plan.md).

## Reproduce this phase
```bash
uv run python -m sentinel.flows monitor   # drift + backtest now
uv run python -m sentinel.flows serve     # run the schedules (Ctrl+C to stop)
```
