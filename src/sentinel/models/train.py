"""Train, compare and register every model on the gold dataset.

Discipline (decided before any test number was seen):
- the champion is chosen on the VALIDATION landmark, never on test;
- calibration and conformal thresholds are fitted on validation, judged on test;
- ablations reuse the champion's tuned settings and only switch feature groups.

Outputs: ``reports/model_comparison.json`` (every number in the README comes from it),
``artifacts/model/bundle.joblib`` (what the API serves) and an MLflow run per model.
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.log import configure_logging, get_logger
from sentinel.models import metrics
from sentinel.models.binary import LightGBM, Scorer, ladder
from sentinel.models.calibrate import Calibrator
from sentinel.models.conformal import ConformalBands
from sentinel.models.features import BUNDLE_VERSION, CATEGORICAL, Preprocessor, feature_names
from sentinel.models.survival import (
    HORIZONS,
    BoostedSurvival,
    CauseSpecificCox,
    aalen_johansen,
    survival_design,
)

log = get_logger(__name__)

ABLATIONS: dict[str, tuple[str, ...]] = {
    "financial_only": ("financial",),
    "filing_only": ("filing",),
    "register_only": ("register",),
    "register+filing": ("register", "filing"),
    "all_but_gazette": ("register", "filing", "financial"),
    "all": ("register", "filing", "gazette", "financial"),
    "all+macro": ("register", "filing", "gazette", "financial", "macro"),
}
SURVIVAL_FEATURES = [
    "age_years",
    "accounts_overdue_days",
    "confirmation_overdue_days",
    "charges_outstanding",
    "strike_off_proposed",
    "has_electronic_accounts",
    "last_days_late",
    "late_filings_3y",
    "days_since_last_filing",
    "petitions_12m",
    "has_financials",
    "negative_net_worth",
    "net_worth_to_assets",
    "current_ratio",
    "cash_to_assets",
    "log_total_assets",
]
BOOSTED_SURVIVAL_ROWS = 10_000  # boosted Cox loss is O(n²): 40k rows took 1.8 h
ECE_GATE = 0.01
AUC_TOLERANCE = 0.005


@dataclass
class Split:
    x: pd.DataFrame
    y: np.ndarray
    w: np.ndarray
    frame: pl.DataFrame


def _split(frame: pl.DataFrame, pre: Preprocessor, name: str) -> Split:
    part = frame.filter(pl.col("split") == name)
    return Split(
        pre.transform(part),
        part["y_12m"].cast(pl.Int8).to_numpy().astype(int),
        part["weight"].to_numpy().astype(float),
        part,
    )


def _evaluate(model: Scorer, valid: Split, test: Split) -> dict[str, Any]:
    raw_valid, raw_test = model.score(valid.x), model.score(test.x)
    calibrator = Calibrator().fit(raw_valid, valid.y.astype(float), valid.w)
    pd_test = calibrator.predict(raw_test)
    return {
        "valid": metrics.summary(valid.y.astype(float), raw_valid, valid.w),
        "test": metrics.summary(test.y.astype(float), raw_test, test.w)
        | {
            "ece": round(
                metrics.expected_calibration_error(test.y.astype(float), pd_test, test.w), 5
            ),
            "brier": round(metrics.brier(test.y.astype(float), pd_test, test.w), 6),
            "mean_pd": round(float(np.average(pd_test, weights=test.w)), 5),
        },
        "_calibrator": calibrator,
        "_pd_test": pd_test,
    }


def _segments(test: Split, pd_test: np.ndarray) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for column in ("accounts_category", "sic_section", "t0"):
        groups = test.frame[column].cast(pl.String).fill_null("unknown").to_numpy()
        table = {}
        for g in np.unique(groups):
            mask = groups == g
            events = int(test.y[mask].sum())
            if events >= 30:  # noqa: PLR2004 - too few failures for a stable AUC
                table[str(g)] = {
                    "auc": round(
                        metrics.weighted_auc(
                            test.y[mask].astype(float), pd_test[mask], test.w[mask]
                        ),
                        4,
                    ),
                    "events": events,
                }
        out[column] = table
    return out


def _survival(train: pl.DataFrame, test: pl.DataFrame, pre: Preprocessor) -> dict[str, Any]:
    names = [f for f in SURVIVAL_FEATURES if f in pre.features]
    x_train, design = survival_design(pre.transform(train), names)
    x_test, _ = survival_design(pre.transform(test), names, design)
    time_train, time_test = (
        train["time_days"].to_numpy().astype(float),
        test["time_days"].to_numpy().astype(float),
    )
    cause_train, cause_test = (
        train["cause"].to_numpy().astype(np.int64),
        test["cause"].to_numpy().astype(np.int64),
    )
    w_train, w_test = (
        train["weight"].to_numpy().astype(float),
        test["weight"].to_numpy().astype(float),
    )
    started = time.perf_counter()
    cox = CauseSpecificCox().fit(x_train, time_train, cause_train, w_train)
    cif = cox.cif(x_test)
    naive = cox.single_risk(x_test)
    observed = aalen_johansen(time_test, cause_test, w_test)
    rng = np.random.default_rng(42)
    rows = rng.choice(len(x_train), size=min(BOOSTED_SURVIVAL_ROWS, len(x_train)), replace=False)
    boosted = BoostedSurvival().fit(
        x_train.iloc[rows], time_train[rows], cause_train[rows], w_train[rows]
    )
    risk_boosted = boosted.risk(x_test)
    by_horizon = {}
    for i, h in enumerate(HORIZONS):
        known = ~((cause_test == 0) & (time_test < h))  # censored before h: outcome unknown
        y_h = ((cause_test == 1) & (time_test <= h)).astype(float)[known]
        by_horizon[f"{h}d"] = {
            "auc_cox": round(metrics.weighted_auc(y_h, cif[known, i], w_test[known]), 4),
            "auc_boosted": round(metrics.weighted_auc(y_h, risk_boosted[known], w_test[known]), 4),
            "observed_incidence": round(float(observed[i]), 5),
            "predicted_cif": round(float(np.average(cif[:, i], weights=w_test)), 5),
            "predicted_single_risk": round(float(np.average(naive[:, i], weights=w_test)), 5),
        }
    ratios = cox.hazard_ratios()
    return {
        "horizons": by_horizon,
        "hazard_ratios": {k: round(float(v), 3) for k, v in ratios["exp(coef)"].head(10).items()},
        "seconds": round(time.perf_counter() - started, 1),
        "_cox": cox,
        "_design": design,
        "_features": names,
    }


def _ablations(frame: pl.DataFrame, params: dict[str, Any]) -> dict[str, dict[str, float]]:
    out = {}
    for name, groups in ABLATIONS.items():
        pre = Preprocessor(feature_names(groups)).fit(frame.filter(pl.col("split") == "train"))
        train, valid, test = (_split(frame, pre, s) for s in ("train", "valid", "test"))
        model = LightGBM(params=params).fit(train.x, train.y, valid.x, valid.y, valid.w)
        score = model.score(test.x)
        out[name] = {
            "auc": round(metrics.weighted_auc(test.y.astype(float), score, test.w), 4),
            "capture_top10": round(metrics.capture_rate(test.y.astype(float), score, test.w), 4),
        }
        log.info("ablation", name=name, **out[name])
    return out


def _log_mlflow(settings: Settings, report: dict[str, Any], bundle_path: Path) -> None:
    try:
        import mlflow  # noqa: PLC0415 - training-only dependency
    except ImportError:  # pragma: no cover
        return
    mlflow.set_tracking_uri(f"sqlite:///{(settings.artifacts_dir / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("sentinel-pd-12m")
    for name, result in report["models"].items():
        with mlflow.start_run(run_name=name):
            mlflow.log_params({"model": name, "dataset_rows": report["dataset"]["rows"]})
            mlflow.log_metrics({f"test_{k}": v for k, v in result["test"].items()})
            mlflow.log_metrics({f"valid_{k}": v for k, v in result["valid"].items()})
            if name == report["champion"] and report["promotion"]["bundle_written"]:
                mlflow.log_artifact(str(bundle_path))


def _compatible_bundle(path: Path) -> bool:
    """An existing bundle built for this feature code (else the new one must replace it,
    even if the promotion gate would keep the old one)."""
    if not path.exists():
        return False
    try:
        return bool(joblib.load(path).get("version") == BUNDLE_VERSION)
    except Exception:  # an unreadable bundle is not compatible
        return False


def promotion_decision(new: dict[str, float], current: dict[str, float] | None) -> tuple[bool, str]:
    """Promote only if calibration passes and AUC is no worse than the champion's − 0.005."""
    if new["ece"] > ECE_GATE:
        return False, f"ECE {new['ece']} exceeds {ECE_GATE}"
    if current and new["auc"] < current["auc"] - AUC_TOLERANCE:
        return False, f"AUC {new['auc']} below champion {current['auc']} - {AUC_TOLERANCE}"
    return True, "passes the calibration and AUC gates"


def run(settings: Settings, trials: int = 30, skip: tuple[str, ...] = ()) -> dict[str, Any]:
    frame = pl.read_parquet(settings.gold_dir / "observations.parquet")
    features = feature_names()
    pre = Preprocessor(features).fit(frame.filter(pl.col("split") == "train"))
    train, valid, test = (_split(frame, pre, s) for s in ("train", "valid", "test"))
    report: dict[str, Any] = {
        "dataset": {
            "rows": frame.height,
            "landmarks": sorted(str(d) for d in frame["t0"].unique().to_list()),
            "by_split": {
                s.frame["split"][0]: {
                    "rows": s.frame.height,
                    "events_12m": int(s.y.sum()),
                    "base_rate": round(metrics.base_rate(s.y.astype(float), s.w), 5),
                }
                for s in (train, valid, test)
            },
            "features": len(features),
        },
        "models": {},
    }
    fitted: dict[str, Any] = {}
    for model in ladder(trials):
        if model.name in skip:
            continue
        started = time.perf_counter()
        model.fit(train.x, train.y, valid.x, valid.y, valid.w)
        result = _evaluate(model, valid, test)
        result["seconds"] = round(time.perf_counter() - started, 1)
        fitted[model.name] = (model, result.pop("_calibrator"), result.pop("_pd_test"))
        report["models"][model.name] = result
        log.info(
            "model",
            name=model.name,
            valid_auc=result["valid"]["auc"],
            test_auc=result["test"]["auc"],
        )
    champion = max(report["models"], key=lambda n: report["models"][n]["valid"]["auc"])
    report["champion"] = champion
    model, calibrator, pd_test = fitted[champion]
    sectors_valid = valid.frame["sic_section"].fill_null("unknown").to_numpy().astype(object)
    sectors_test = test.frame["sic_section"].fill_null("unknown").to_numpy().astype(object)
    bands = ConformalBands().fit(
        calibrator.predict(model.score(valid.x)), valid.y.astype(float), valid.w, sectors_valid
    )
    report["conformal"] = bands.coverage(pd_test, test.y.astype(float), test.w, sectors_test) | {
        "by_sector": {
            str(g): bands.coverage(pd_test[m], test.y[m].astype(float), test.w[m], sectors_test[m])
            for g in np.unique(sectors_test)
            if (m := sectors_test == g).any() and int(test.y[m].sum()) >= 30  # noqa: PLR2004
        }
    }
    report["calibration_test"] = metrics.calibration_bins(test.y.astype(float), pd_test, test.w)
    report["segments"] = _segments(test, pd_test)
    if "ablations" not in skip and isinstance(fitted.get("M3_lightgbm", (None,))[0], LightGBM):
        report["ablations"] = _ablations(frame, fitted["M3_lightgbm"][0].params)
    survival = _survival(train.frame, test.frame, pre) if "survival" not in skip else {}
    report["survival"] = {k: v for k, v in survival.items() if not k.startswith("_")}
    bundle = {
        "version": BUNDLE_VERSION,
        "preprocessor": pre,
        "model": model,
        "calibrator": calibrator,
        "conformal": bands,
        "cox": survival.get("_cox"),
        "cox_features": survival.get("_features"),
        "cox_design": survival.get("_design"),
        "champion": champion,
        "categorical": CATEGORICAL,
    }
    out_dir = settings.artifacts_dir / "model"
    out_dir.mkdir(parents=True, exist_ok=True)
    previous = settings.reports_dir / "model_comparison.json"
    current = (
        json.loads(previous.read_text())["models"][json.loads(previous.read_text())["champion"]][
            "test"
        ]
        if previous.exists()
        else None
    )
    promote, reason = promotion_decision(report["models"][champion]["test"], current)
    report["promotion"] = {"promoted": promote, "reason": reason}
    bundle_path = out_dir / "bundle.joblib"
    written = promote or not _compatible_bundle(bundle_path)
    if written:
        joblib.dump(bundle, bundle_path)
    report["promotion"]["bundle_written"] = written
    reports = settings.reports_dir
    reports.mkdir(exist_ok=True)
    (reports / "model_comparison.json").write_text(
        json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8"
    )
    _log_mlflow(settings, report, bundle_path)
    log.info("champion", name=champion, promoted=promote, reason=reason)
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Train and compare the Sentinel models")
    parser.add_argument("--trials", type=int, default=30, help="Optuna trials for LightGBM")
    parser.add_argument(
        "--skip", nargs="*", default=[], help="model names, 'ablations' or 'survival'"
    )
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    run(settings, args.trials, tuple(args.skip))


if __name__ == "__main__":  # pragma: no cover
    main()
