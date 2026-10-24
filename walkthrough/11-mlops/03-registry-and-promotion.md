# 03: Experiment tracking and the promotion gate

**File:** `src/sentinel/models/train.py`

## What it is
Every training run logs each model's validation and test metrics to **MLflow** (a local
SQLite store, browsable with `docker compose --profile mlflow up -d`), with the champion's
bundle attached as an artefact. The full comparison is also written to
`reports/model_comparison.json`, which is committed. Every number in the README comes from
that file.

## The promotion gate
A newly trained champion replaces the serving model only if:
1. its **calibration error (ECE) ≤ 0.01** on the test landmarks, and
2. its **test AUC ≥ the current champion's − 0.005** (small noise is tolerated; a real drop
   is not).

Otherwise the bundle is not overwritten, and the report records why.

**Analogy:** a new pilot doesn't fly passengers because they did well in the simulator once;
they pass a check ride against the standard the current crew meets.

## Discipline that keeps the numbers honest
- The champion is chosen on the **validation** landmark, never on test.
- Calibration and conformal thresholds are fitted on validation and judged on test.
- Ablations reuse the champion's tuned settings and only switch feature groups.
