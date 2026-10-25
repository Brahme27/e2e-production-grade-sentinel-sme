"""Feature drift: has the population changed since the model was trained?

Two complementary views, written to ``reports/monitoring/``:
- **PSI** (population stability index) per feature, the credit-risk industry's standard
  number: < 0.10 stable, 0.10–0.25 watch, > 0.25 investigate;
- an **Evidently** HTML report with per-feature distribution plots and statistical tests,
  for a human to browse.

Both samples are drawn *by weight*, so they look like the real population rather than the
case-enriched training sample.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.log import configure_logging, get_logger
from sentinel.models.features import CATEGORICAL, feature_names

log = get_logger(__name__)
PSI_WATCH, PSI_ALERT = 0.10, 0.25
SAMPLE_ROWS = 20_000
BINS = 10


def population_like(frame: pl.DataFrame, rows: int, seed: int) -> pl.DataFrame:
    """Resample rows with probability proportional to their sampling weight."""
    weights = frame["weight"].to_numpy().astype(float)
    rng = np.random.default_rng(seed)
    picks = rng.choice(
        frame.height, size=min(rows, frame.height), replace=True, p=weights / weights.sum()
    )
    return frame[picks]


def psi(reference: np.ndarray, current: np.ndarray, bins: int = BINS) -> float:
    """Population stability index on reference-decile bins (missing values get their own bin)."""
    ref_missing, cur_missing = np.isnan(reference), np.isnan(current)
    ref, cur = reference[~ref_missing], current[~cur_missing]
    edges = (
        np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1))) if ref.size else np.array([0.0])
    )
    ref_counts = np.append(
        np.histogram(np.clip(ref, edges[0], edges[-1]), edges)[0], ref_missing.sum()
    )
    cur_counts = np.append(
        np.histogram(np.clip(cur, edges[0], edges[-1]), edges)[0], cur_missing.sum()
    )
    p = np.maximum(ref_counts / max(ref_counts.sum(), 1), 1e-6)
    q = np.maximum(cur_counts / max(cur_counts.sum(), 1), 1e-6)
    return float(np.sum((q - p) * np.log(q / p)))


def psi_categorical(reference: pd.Series, current: pd.Series) -> float:
    levels = sorted(set(reference.astype(str)) | set(current.astype(str)))
    p = np.maximum(
        reference.astype(str).value_counts(normalize=True).reindex(levels, fill_value=0).to_numpy(),
        1e-6,
    )
    q = np.maximum(
        current.astype(str).value_counts(normalize=True).reindex(levels, fill_value=0).to_numpy(),
        1e-6,
    )
    return float(np.sum((q - p) * np.log(q / p)))


def status(value: float) -> str:
    return "alert" if value > PSI_ALERT else "watch" if value > PSI_WATCH else "stable"


def drift_report(
    reference: pl.DataFrame, current: pl.DataFrame, out_dir: Path, html: bool = True
) -> dict[str, Any]:
    names = [n for n in feature_names() if n in reference.columns and n in current.columns]
    ref = reference.select(names).to_pandas()
    cur = current.select(names).to_pandas()
    table: dict[str, dict[str, Any]] = {}
    for name in names:
        if name in CATEGORICAL:
            value = psi_categorical(ref[name].fillna("unknown"), cur[name].fillna("unknown"))
        else:
            value = psi(ref[name].astype(float).to_numpy(), cur[name].astype(float).to_numpy())
        table[name] = {"psi": round(value, 4), "status": status(value)}
    ranked = dict(sorted(table.items(), key=lambda kv: -kv[1]["psi"]))
    summary: dict[str, Any] = {
        "features": len(names),
        "alerts": [k for k, v in ranked.items() if v["status"] == "alert"],
        "watch": [k for k, v in ranked.items() if v["status"] == "watch"],
        "psi": ranked,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "drift.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    if html:
        from evidently import Report  # noqa: PLC0415 - heavy, monitoring-only import
        from evidently.presets import DataDriftPreset  # noqa: PLC0415

        # Evidently rejects a column that is entirely empty on either side (e.g. a source
        # not harvested for one period); PSI above already covers those columns
        usable = [n for n in names if ref[n].notna().any() and cur[n].notna().any()]
        Report([DataDriftPreset()]).run(cur[usable], ref[usable]).save_html(
            str(out_dir / "drift.html")
        )
        summary["html_skipped"] = sorted(set(names) - set(usable))
        (out_dir / "drift.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    log.info("drift", alerts=summary["alerts"], watch=summary["watch"][:8])
    return summary


def run(settings: Settings) -> dict[str, Any]:
    gold = pl.read_parquet(settings.gold_dir / "observations.parquet")
    reference = population_like(gold.filter(pl.col("split") == "train"), SAMPLE_ROWS, 1)
    current = population_like(gold.filter(pl.col("split") == "test"), SAMPLE_ROWS, 2)
    return drift_report(reference, current, settings.reports_dir / "monitoring")


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Feature drift report (PSI + Evidently)").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    run(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
