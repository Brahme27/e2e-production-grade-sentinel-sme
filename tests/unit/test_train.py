"""The training pipeline end to end on a synthetic gold table."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import polars as pl
import pytest

from sentinel.config import Settings
from sentinel.models import train
from sentinel.models.features import BUNDLE_VERSION, CATEGORICAL, GROUPS

RNG = np.random.default_rng(11)
SPLITS = (("train", date(2021, 2, 1)), ("valid", date(2023, 8, 1)), ("test", date(2024, 5, 1)))


def synthetic_gold(n_per_split: int = 1500) -> pl.DataFrame:
    frames = []
    for split, t0 in SPLITS:
        n = n_per_split
        data: dict[str, object] = {}
        for group in GROUPS.values():
            for name in group:
                if name in CATEGORICAL:
                    data[name] = RNG.choice(["F", "G", "M"], size=n).tolist()
                else:
                    data[name] = RNG.normal(size=n)
        risk = 1.5 * np.asarray(data["late_filings_3y"]) + 1.0 * np.asarray(
            data["net_worth_to_assets"]
        )
        p = 1 / (1 + np.exp(-(risk - 2.5)))
        y = RNG.random(n) < p
        exit_ = (~y) & (RNG.random(n) < 0.1)
        time = np.where(y, RNG.integers(30, 365, n), np.where(exit_, RNG.integers(30, 700, n), 900))
        frames.append(
            pl.DataFrame(data).with_columns(
                pl.lit(split).alias("split"),
                pl.lit(t0).alias("t0"),
                pl.Series("y_12m", y),
                pl.Series("cause", np.where(y, 1, np.where(exit_, 2, 0))),
                pl.Series("time_days", time),
                pl.Series("weight", np.where(y, 1.0, 5.0)),
            )
        )
    return pl.concat(frames)


def test_training_pipeline_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", artifacts_dir=tmp_path / "art", reports_dir=tmp_path / "reports"
    )
    settings.gold_dir.mkdir(parents=True)
    synthetic_gold().write_parquet(settings.gold_dir / "observations.parquet")
    monkeypatch.setattr(train, "BOOSTED_SURVIVAL_ROWS", 800)
    report = train.run(settings, trials=2, skip=("M2_ebm",))
    assert set(report["models"]) == {"B0_rules", "B1_taffler_style", "M1_logistic", "M3_lightgbm"}
    champion = report["champion"]
    assert report["models"][champion]["valid"]["auc"] == max(
        m["valid"]["auc"] for m in report["models"].values()
    )
    assert report["models"][champion]["test"]["auc"] > report["models"]["B0_rules"]["test"]["auc"]
    assert 0 <= report["conformal"]["failure_coverage"] <= 1
    assert set(report["ablations"]) == set(train.ABLATIONS)
    assert set(report["survival"]["horizons"]) == {"182d", "365d", "548d", "730d"}
    assert {"accounts_category", "sic_section", "t0"} == set(report["segments"])
    saved = json.loads((tmp_path / "reports" / "model_comparison.json").read_text())
    assert saved["champion"] == champion
    bundle = joblib.load(settings.artifacts_dir / "model" / "bundle.joblib")
    assert bundle["champion"] == champion and bundle["cox"] is not None
    assert (settings.artifacts_dir / "mlflow.db").exists()
    from sentinel import results  # noqa: PLC0415

    memo = {
        "written": 4,
        "prompt_version": "memo-v1",
        "numeric_faithfulness": 0.95,
        "numbers_traced": 19,
        "numbers_cited": 20,
        "verified_first_draft": 3,
        "verified_after_correction": 1,
        "flagged": 0,
    }
    (tmp_path / "reports" / "memo_eval.json").write_text(json.dumps(memo))
    page = results.run(settings, out=tmp_path / "RESULTS.md").read_text(encoding="utf-8")
    assert "figures traced to the fact sheet: **95.0%** (19 of 20)" in page
    assert "## 12-month insolvency: the model ladder" in page and "★" in page
    assert "## When, not just if" in page and "## What each kind of evidence" in page


def test_an_incompatible_bundle_is_never_kept(tmp_path: Path) -> None:
    old = tmp_path / "bundle.joblib"
    joblib.dump({"champion": "M3_lightgbm"}, old)  # an older bundle without a version
    assert not train._compatible_bundle(old)
    joblib.dump({"version": BUNDLE_VERSION}, old)
    assert train._compatible_bundle(old)
    assert not train._compatible_bundle(tmp_path / "missing.joblib")


def test_promotion_gate() -> None:
    good = {"auc": 0.85, "ece": 0.004}
    assert train.promotion_decision(good, None)[0]
    assert train.promotion_decision(good, {"auc": 0.854, "ece": 0.003})[0]  # within tolerance
    assert not train.promotion_decision(good, {"auc": 0.86, "ece": 0.003})[0]
    assert not train.promotion_decision({"auc": 0.9, "ece": 0.05}, None)[0]  # badly calibrated
