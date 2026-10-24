# 03: The promotion gate

**File:** `src/sentinel/models/train.py` (`promotion_decision`)

## What it is
The rule that decides whether a newly trained model replaces the one the API is serving.
A challenger is promoted only if:

1. its calibration error on test is at most **0.01**, and
2. its test AUC is no more than **0.005 below** the current champion's.

Otherwise the new bundle is not written. The report records `promotion.promoted` and the
reason, and the old model keeps serving.

## Why it matters
Monthly retraining is automatic, so something must stop a bad month (a broken download, a
data glitch) from silently degrading every score. Under the PRA's SS1/23 model-risk
principles, model changes need a documented, repeatable approval rule.

**Analogy:** a new goalkeeper has to match the current one in training before they get
the shirt.

## How it works
`train.py` reads the previous `reports/model_comparison.json`, compares the champion's test
metrics, then writes `artifacts/model/bundle.joblib` (preprocessor, model, calibrator, bands,
Cox curves) only if the challenger passes. The first ever run always writes a bundle. Every
run is logged to MLflow (`artifacts/mlflow.db`) either way, so rejected challengers can
still be inspected.

## How to run
```bash
uv run poe train
docker compose --profile mlflow up -d   # then open http://localhost:5000
```
