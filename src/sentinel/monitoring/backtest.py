"""Realised-performance backtest: as outcomes mature, does the champion still rank and
calibrate as well as it did when it was approved?

For every landmark whose 12-month outcomes are known, score it with the *current* bundle
and report AUC, Gini (= 2·AUC − 1) and calibration-in-the-large (mean predicted PD vs the
observed insolvency rate). An alert fires if Gini falls more than 5 points below its
validation value, the trigger the monitoring plan (docs/monitoring-plan.md) sets for a
model review.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from typing import Any

import joblib
import numpy as np
import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.log import configure_logging, get_logger
from sentinel.models import metrics

log = get_logger(__name__)
GINI_DROP_ALERT = 0.05
CALIBRATION_RATIO = (0.67, 1.5)  # mean predicted PD / observed rate
COVERAGE_ALERT = 0.85  # share of failures banded watch-or-worse (target 90%)
MATURITY_DAYS = 365


def _landmark(part: pl.DataFrame, bundle: dict[str, Any]) -> dict[str, Any]:
    x = bundle["preprocessor"].transform(part)
    pd12 = bundle["calibrator"].predict(bundle["model"].score(x))
    y = part["y_12m"].cast(pl.Int8).to_numpy().astype(float)
    w = part["weight"].to_numpy().astype(float)
    auc = metrics.weighted_auc(y, pd12, w)
    predicted, observed = float(np.average(pd12, weights=w)), metrics.base_rate(y, w)
    sectors = part["sic_section"].fill_null("unknown").to_numpy().astype(object)
    coverage = bundle["conformal"].coverage(pd12, y, w, sectors)["failure_coverage"]
    return {
        "split": part["split"][0],
        "auc": round(auc, 4),
        "gini": round(2 * auc - 1, 4),
        "predicted_rate": round(predicted, 5),
        "observed_rate": round(observed, 5),
        "calibration_ratio": round(predicted / observed, 3) if observed > 0 else None,
        "failure_coverage": round(coverage, 4),
        "events": int(y.sum()),
    }


def backtest(frame: pl.DataFrame, bundle: dict[str, Any], follow_up_end: date) -> dict[str, Any]:
    landmarks = {
        t0.isoformat(): _landmark(frame.filter(pl.col("t0") == t0), bundle)
        for t0 in sorted(frame["t0"].unique().to_list())
        if (follow_up_end - t0).days >= MATURITY_DAYS  # only once the outcome is known
    }
    valid = [v["gini"] for v in landmarks.values() if v["split"] == "valid"]
    baseline = valid[0] if valid else None
    alerts: dict[str, list[str]] = {"gini": [], "calibration": [], "coverage": []}
    for t, v in landmarks.items():
        if v["split"] != "test":
            continue
        if baseline is not None and v["gini"] < baseline - GINI_DROP_ALERT:
            alerts["gini"].append(t)
        ratio = v["calibration_ratio"]
        if ratio is not None and not CALIBRATION_RATIO[0] <= ratio <= CALIBRATION_RATIO[1]:
            alerts["calibration"].append(t)
        if v["failure_coverage"] < COVERAGE_ALERT:
            alerts["coverage"].append(t)
    return {"validation_gini": baseline, "landmarks": landmarks, "alerts": alerts}


def run(settings: Settings, follow_up_end: date = date(2026, 10, 1)) -> dict[str, Any]:
    frame = pl.read_parquet(settings.gold_dir / "observations.parquet")
    bundle = joblib.load(settings.artifacts_dir / "model" / "bundle.joblib")
    result = backtest(frame, bundle, follow_up_end)
    out = settings.reports_dir / "monitoring"
    out.mkdir(parents=True, exist_ok=True)
    (out / "backtest.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    log.info("backtest", alerts=result["alerts"], validation_gini=result["validation_gini"])
    return result


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Realised-performance backtest").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    run(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
