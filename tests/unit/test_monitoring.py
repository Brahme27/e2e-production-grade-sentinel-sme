"""Monitoring (PSI, drift report, backtest) and the scheduled batch-scoring flow."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pytest

from sentinel import flows, portfolio
from sentinel.config import Settings
from sentinel.models import train
from sentinel.monitoring import backtest, drift
from tests.unit.test_train import synthetic_gold

RNG = np.random.default_rng(3)


def test_psi_flags_shift_and_handles_missing() -> None:
    base = RNG.normal(size=20000)
    assert drift.psi(base, RNG.normal(size=20000)) < 0.02
    assert drift.psi(base, RNG.normal(1.0, size=20000)) > drift.PSI_ALERT
    with_gaps = np.where(RNG.random(20000) < 0.3, np.nan, RNG.normal(size=20000))
    assert drift.psi(base, with_gaps) > drift.PSI_WATCH  # a jump in missingness is drift too
    import pandas as pd  # noqa: PLC0415

    same = pd.Series(["F", "G"] * 500)
    assert drift.psi_categorical(same, same) == pytest.approx(0.0, abs=1e-9)
    assert (
        drift.status(0.3) == "alert"
        and drift.status(0.15) == "watch"
        and drift.status(0.01) == "stable"
    )


def test_drift_report_and_population_like_sampling(tmp_path: Path) -> None:
    gold = synthetic_gold(600)
    reference = drift.population_like(gold.filter(pl.col("split") == "train"), 500, 1)
    shifted = gold.filter(pl.col("split") == "test").with_columns(
        pl.col("late_filings_3y") + 3, pl.lit(None, dtype=pl.Float64).alias("days_since_petition")
    )  # an empty column (source not harvested) must not break the HTML report
    summary = drift.drift_report(reference, shifted, tmp_path, html=True)
    assert summary["html_skipped"] == ["days_since_petition"]
    assert "late_filings_3y" in summary["alerts"]
    assert json.loads((tmp_path / "drift.json").read_text())["features"] == summary["features"]
    assert (tmp_path / "drift.html").stat().st_size > 1000


@pytest.fixture(scope="module")
def trained(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    root = tmp_path_factory.mktemp("monitor")
    settings = Settings(
        data_dir=root / "data", artifacts_dir=root / "art", reports_dir=root / "reports"
    )
    settings.gold_dir.mkdir(parents=True)
    synthetic_gold(700).write_parquet(settings.gold_dir / "observations.parquet")
    train.run(settings, trials=1, skip=("M2_ebm", "ablations", "survival"))
    return settings


def test_backtest_reports_matured_landmarks_and_alerts(trained: Settings) -> None:
    import joblib  # noqa: PLC0415

    bundle = joblib.load(trained.artifacts_dir / "model" / "bundle.joblib")
    frame = pl.read_parquet(trained.gold_dir / "observations.parquet")
    result = backtest.backtest(frame, bundle, follow_up_end=date(2026, 10, 1))
    assert set(result["landmarks"]) == {"2021-02-01", "2023-08-01", "2024-05-01"}
    assert result["validation_gini"] == result["landmarks"]["2023-08-01"]["gini"]
    early = backtest.backtest(frame, bundle, follow_up_end=date(2024, 6, 1))  # 2024 not matured
    assert "2024-05-01" not in early["landmarks"]
    degraded = frame.with_columns(
        pl.when(pl.col("split") == "test")
        .then(~pl.col("y_12m"))
        .otherwise(pl.col("y_12m"))
        .alias("y_12m")
    )
    assert backtest.backtest(degraded, bundle, date(2026, 10, 1))["alerts"]["gini"] == [
        "2024-05-01"
    ]
    row = result["landmarks"]["2024-05-01"]
    assert 0 <= row["failure_coverage"] <= 1 and row["calibration_ratio"] is not None
    assert set(result["alerts"]) == {"gini", "calibration", "coverage"}


def test_weekly_batch_scoring_posts_band_jumps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        artifacts_dir=tmp_path,
        database_url=f"sqlite:///{(tmp_path / 'p.db').as_posix()}",
        alert_webhook_url="https://hooks.example/abc",
    )
    engine = portfolio.make_engine(settings.database_url)
    portfolio_id = portfolio.create_portfolio(engine, "book", ["00000001", "00000002"])
    first = {"00000001": ("low", 0.002), "00000002": ("watch", 0.02)}
    portfolio.execute_run(
        engine,
        portfolio.start_run(engine, portfolio_id),
        lambda n: {"pd_12m": first[n][1], "band": first[n][0], "company_name": n},
    )
    later = {"00000001": ("high", 0.09), "00000002": ("watch", 0.021)}

    class FakeScorer:
        def score(self, number: str) -> dict[str, Any]:
            return {
                "pd_12m": later[number][1],
                "band": later[number][0],
                "company_name": f"CO {number}",
            }

    posted: list[dict[str, Any]] = []
    monkeypatch.setattr("sentinel.api.app.load_scorer", lambda s: FakeScorer())
    monkeypatch.setattr(flows, "notify", lambda url, alerts: posted.extend(alerts))
    alerts = flows.score_all_portfolios(settings)
    assert [a["company_number"] for a in alerts] == ["00000001"] and alerts[0]["jump"] == 2
    assert posted == alerts
    monkeypatch.setattr("sentinel.api.app.load_scorer", lambda s: None)
    with pytest.raises(RuntimeError, match="train"):
        flows.score_all_portfolios(settings)


def test_notify_formats_a_webhook_message(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict[str, Any] = {}

    class Ok:
        def raise_for_status(self) -> None:
            return None

    def fake_post(url: str, json: dict[str, Any], timeout: int) -> Ok:
        sent.update(url=url, body=json)
        return Ok()

    monkeypatch.setattr(flows.httpx, "post", fake_post)
    flows.notify(
        "https://hooks.example/x",
        [
            {
                "company_name": "ACME LTD",
                "company_number": "1",
                "from": "low",
                "to": "high",
                "pd_to": 0.0834,
            }
        ],
    )
    assert "ACME LTD: low → high (PD 8.3%)" in sent["body"]["text"]
