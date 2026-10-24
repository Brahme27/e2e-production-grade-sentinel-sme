"""Models on synthetic data with a known truth: metrics, ladder, calibration, conformal, survival."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from lifelines import AalenJohansenFitter

from sentinel.models import metrics
from sentinel.models.binary import EBM, LightGBM, LinearModel, RuleBaseline
from sentinel.models.calibrate import Calibrator
from sentinel.models.conformal import ConformalBands, weighted_quantile
from sentinel.models.features import Preprocessor, matrix_for_linear
from sentinel.models.survival import (
    BoostedSurvival,
    CauseSpecificCox,
    aalen_johansen,
    survival_design,
)

RNG = np.random.default_rng(7)


def synthetic(n: int = 4000) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray]:
    """Two causes with exponential times; x1 drives insolvency, x2 drives exits."""
    x = pd.DataFrame(
        {
            "x1": RNG.normal(size=n),
            "x2": RNG.normal(size=n),
            "negative_net_worth": (RNG.random(n) < 0.2).astype(float),
            "accounts_overdue": (RNG.random(n) < 0.1).astype(float),
        }
    )
    rate1 = 0.0004 * np.exp(1.2 * x["x1"] + 0.8 * x["negative_net_worth"])
    rate2 = 0.0006 * np.exp(0.9 * x["x2"])
    t1, t2 = RNG.exponential(1 / rate1), RNG.exponential(1 / rate2)
    follow_up = 900.0
    time = np.minimum(np.minimum(t1, t2), follow_up)
    cause = np.where(time == follow_up, 0, np.where(t1 < t2, 1, 2)).astype(np.int64)
    return x, time, cause, np.ones(n)


# ---------------------------------------------------------------- metrics
def test_weighted_metrics_on_known_cases() -> None:
    y = np.array([1, 0, 0, 0, 1, 0], dtype=float)
    score = np.array([0.9, 0.8, 0.1, 0.2, 0.7, 0.3])
    w = np.ones(6)
    assert metrics.weighted_auc(y, score, w) == pytest.approx(0.875)
    assert metrics.capture_rate(y, score, np.ones(6), top=1 / 3) == pytest.approx(0.5)
    heavy = np.array([1, 1, 1, 1, 1, 100.0])  # one control standing for 100 companies
    assert metrics.base_rate(y, heavy) == pytest.approx(2 / 105)
    assert metrics.ks_statistic(y, score, w) > 0
    assert metrics.expected_calibration_error(y, y, w) == pytest.approx(0.0)
    table = metrics.calibration_bins(y, score, w, bins=3)
    assert sum(r["weight"] for r in table) == pytest.approx(6)
    assert set(metrics.summary(y, score, w)) >= {"auc", "pr_auc", "capture_top10", "base_rate"}


# ---------------------------------------------------------------- features
def test_preprocessor_clips_on_train_and_keeps_categories() -> None:
    train = pl.DataFrame(
        {"current_ratio": [float(i) for i in range(100)], "sic_section": ["F"] * 60 + ["G"] * 40}
    )
    pre = Preprocessor(["current_ratio", "sic_section"]).fit(train)
    test = pre.transform(pl.DataFrame({"current_ratio": [1e6, None], "sic_section": ["Z", None]}))
    assert test["current_ratio"].iloc[0] == pytest.approx(98.01)
    assert np.isnan(test["current_ratio"].iloc[1])
    assert list(test["sic_section"].cat.categories) == ["F", "G"]  # unseen levels → missing
    matrix, _ = matrix_for_linear(
        test.assign(sic_section=pd.Categorical(["F", "G"], categories=["F", "G"]))
    )
    assert {"current_ratio_missing", "sic_section_F"} <= set(matrix.columns)
    assert not matrix.isna().any().any()


# ---------------------------------------------------------------- binary ladder
def test_ladder_learns_the_signal_and_calibrates() -> None:
    x, time, cause, w = synthetic(6000)
    y = ((cause == 1) & (time <= 365)).astype(int)
    train, valid = slice(0, 4000), slice(4000, None)
    rules = RuleBaseline().fit(x[train], y[train])
    logistic = LinearModel("M1").fit(x[train], y[train])
    gbm = LightGBM(trials=2).fit(x[train], y[train], x[valid], y[valid], w[valid])
    ebm = EBM(interactions=0).fit(x[train], y[train])
    auc = {
        m.name: metrics.weighted_auc(y[valid], m.score(x[valid]), w[valid])
        for m in (rules, logistic, gbm, ebm)
    }
    assert (
        auc["M1"] > auc["B0_rules"]
        and auc["M3_lightgbm"] > auc["B0_rules"]
        and auc["M2_ebm"] > auc["B0_rules"]
    )
    calibrated = (
        Calibrator()
        .fit(logistic.score(x[valid]), y[valid], w[valid])
        .predict(logistic.score(x[valid]))
    )
    assert calibrated.mean() == pytest.approx(y[valid].mean(), abs=0.002)


# ---------------------------------------------------------------- conformal
def test_conformal_bands_cover_failures() -> None:
    n = 20000
    p = RNG.beta(1, 60, size=n)
    y = (RNG.random(n) < p).astype(float)
    groups = np.where(RNG.random(n) < 0.5, "F", "G").astype(object)
    w = np.ones(n)
    half = n // 2
    bands = ConformalBands(alpha=0.1).fit(p[:half], y[:half], w[:half], groups[:half])
    result = bands.coverage(p[half:], y[half:], w[half:], groups[half:])
    assert result["failure_coverage"] >= 0.86  # ≥ 90% in expectation; finite-sample slack
    assert result["survivor_high_rate"] <= 0.13
    assert set(bands.band(p[:50], groups[:50])) <= {"low", "watch", "high", "critical"}
    assert {"F", "G", "__all__"} <= set(bands.thresholds)
    assert weighted_quantile(np.arange(10.0), np.ones(10), 0.5) in {4.0, 5.0}


# ---------------------------------------------------------------- survival
def test_aalen_johansen_matches_lifelines() -> None:
    _, time, cause, w = synthetic(3000)
    ours = aalen_johansen(time, cause, w, (365, 730))
    reference = AalenJohansenFitter(calculate_variance=False).fit(time, cause, event_of_interest=1)
    curve = reference.cumulative_density_
    expected = [float(curve[curve.index <= h].iloc[-1, 0]) for h in (365, 730)]
    assert ours == pytest.approx(expected, abs=1e-6)


def test_cause_specific_cif_is_calibrated_and_below_single_risk() -> None:
    x, time, cause, w = synthetic(5000)
    design, medians = survival_design(x, ["x1", "x2", "negative_net_worth"])
    model = CauseSpecificCox().fit(design, time, cause, w)
    cif = model.cif(design, (365, 730))
    naive = model.single_risk(design, (365, 730))
    observed = aalen_johansen(time, cause, w, (365, 730))
    assert np.all(cif <= naive + 1e-12)  # exits remove firms from risk
    assert cif.mean(axis=0) == pytest.approx(observed, rel=0.15)
    ratios = model.hazard_ratios()
    assert ratios.index[0] == "x1" and ratios.loc["x1", "exp(coef)"] == pytest.approx(
        np.exp(1.2), rel=0.2
    )
    again, _ = survival_design(x.assign(x1=np.nan), ["x1", "x2", "negative_net_worth"], medians)
    assert not again.isna().any().any()


def test_survival_design_drops_constant_columns_and_fits_extreme_scales() -> None:
    x, time, cause, w = synthetic(3000)
    raw = x.assign(days=x["x1"] * 5000 + 20000, never=0.0)  # huge scale; a silent source
    design, stats = survival_design(raw, ["x1", "days", "never", "negative_net_worth"])
    assert "never" not in design.columns and stats["columns"] == [
        "x1",
        "days",
        "negative_net_worth",
    ]
    assert design.abs().max().max() <= 8.0
    model = CauseSpecificCox().fit(design, time, cause, w * 400)  # sample weights like ours
    assert np.isfinite(model.cif(design, (365,))).all()
    scored, _ = survival_design(raw.head(3), ["x1", "days", "never", "negative_net_worth"], stats)
    assert list(scored.columns) == stats["columns"]


def test_boosted_survival_ranks_risk() -> None:
    x, time, cause, w = synthetic(2000)
    design, _ = survival_design(x, ["x1", "x2", "negative_net_worth"])
    model = BoostedSurvival(n_estimators=40).fit(design, time, cause, w)
    risk = model.risk(design)
    y = ((cause == 1) & (time <= 365)).astype(float)
    assert metrics.weighted_auc(y, risk, w) > 0.7
