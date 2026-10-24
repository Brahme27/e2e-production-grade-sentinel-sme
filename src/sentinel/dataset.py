"""Build the modelling dataset, stage by stage (each stage is resumable and cached).

population  every at-risk company at every landmark: outcome + register, filing,
            Gazette and macro features            → silver/population/landmark=*.parquet
sample      all insolvency cases + a random sample of the rest, with weights
                                                   → silver/sample.parquet
financials  fetch and parse each sampled company's latest accounts (the slow stage)
                                                   → bronze/financials/part-*.parquet
gold        join everything, add ratios and the time split
                                                   → gold/observations.parquet
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import yaml

from sentinel.config import Settings, get_settings
from sentinel.features.filing import filing_features, filings
from sentinel.features.financial import fetch_financials, financial_features, latest_documents
from sentinel.features.gazette import gazette_features, name_index, resolve_numbers
from sentinel.features.register import register_features
from sentinel.ingest.accounts_index import CH_HOST
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.macro import macro_features
from sentinel.ingest.register import snapshot_path
from sentinel.ingest.sources import Sources, load_sources
from sentinel.labels.outcomes import INSOLVENCY, outcomes, population
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)

FOLLOW_UP_END = date(2026, 10, 1)  # the latest register snapshot (ADR 0002)
SPLITS = {
    "train": (date(2020, 1, 1), date(2022, 12, 31)),
    "valid": (date(2023, 1, 1), date(2023, 12, 31)),
    "test": (date(2024, 1, 1), date(2025, 12, 31)),
}


def _snapshots(settings: Settings, sources: Sources) -> list[tuple[date, Path]]:
    found = [(s.date, snapshot_path(settings, s)) for s in sources.register_snapshots]
    return [(d, p) for d, p in found if p.exists()]


def resolved_notices(settings: Settings, sources: Sources) -> pl.DataFrame:
    out = settings.silver_dir / "gazette" / "notices_resolved.parquet"
    if out.exists():
        return pl.read_parquet(out)
    source = settings.bronze_dir / "gazette" / "notices.parquet"
    if not source.exists():  # provisional build: register-only labels until the harvest ends
        log.warning("gazette_missing", hint="run `python -m sentinel.ingest.gazette` first")
        return pl.DataFrame(
            schema={
                "company_number": pl.String,
                "published": pl.Date,
                "kind": pl.String,
                "company_name": pl.String,
            }
        )
    notices = pl.read_parquet(source)
    resolved = resolve_numbers(notices, name_index([p for _, p in _snapshots(settings, sources)]))
    out.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_parquet(out)
    stats = resolved.group_by("kind", "match").len().sort("kind", "match")
    log.info("gazette_matching", stats=stats.to_dicts())
    return resolved


def build_population(
    settings: Settings, sources: Sources, t0: date, *, force: bool = False
) -> Path:
    out = settings.silver_dir / "population" / f"landmark={t0}.parquet"
    if out.exists() and not force:
        return out
    snaps = _snapshots(settings, sources)
    current = dict(snaps)[t0]
    previous = max(((d, p) for d, p in snaps if d < t0), default=None)
    later = [(d, p) for d, p in snaps if d > t0]
    snap = pl.scan_parquet(current)
    at_risk = population(snap).collect()
    notices = resolved_notices(settings, sources)
    labels = outcomes(at_risk, notices, later, t0, FOLLOW_UP_END)
    register = register_features(
        snap.join(at_risk.lazy(), on="company_number", how="semi"),
        pl.scan_parquet(previous[1]) if previous else None,
        t0,
    )
    index = pl.scan_parquet(settings.bronze_dir / "accounts_index" / "month=*.parquet")
    filing = filing_features(filings(index), t0)
    gazette = gazette_features(notices.lazy(), t0)
    rates = pl.read_parquet(settings.bronze_dir / "macro" / "bank_rate.parquet")
    frame = (
        labels.lazy()
        .join(register, on="company_number", how="left")
        .join(filing, on="company_number", how="left")
        .join(gazette, on="company_number", how="left")
        .with_columns(
            pl.col("filings_total").is_not_null().alias("has_electronic_accounts"),
            pl.col("petitions_ever").fill_null(0),
            pl.col("petitions_12m").fill_null(0),
            pl.col("petitions_dismissed_12m").fill_null(0),
            *[pl.lit(v).alias(k) for k, v in macro_features(rates, t0).items()],
        )
        .collect()
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out, compression="zstd")
    year = frame.filter(pl.col("time_days") <= 365)  # noqa: PLR2004
    log.info(
        "population",
        t0=str(t0),
        companies=frame.height,
        insolvency_12m=round(year.filter(pl.col("cause") == INSOLVENCY).height / frame.height, 5),
        exit_12m=round(year.filter(pl.col("cause") == 2).height / frame.height, 5),  # noqa: PLR2004
        label_sources=frame["label_source"].value_counts().to_dicts(),
    )
    return out


def sample(settings: Settings, landmarks: list[date], config: dict[str, Any]) -> pl.DataFrame:
    """Stratified sample per landmark; weight = 1 / inclusion rate.

    Stratum 1 (kept in full): any sign of a liquidation or administration within the
    horizon, from the register or the Gazette, solvent or not. Stratum 2: everyone else, at
    ``control_rate``. Strata use screening signals rather than final labels, so the weights
    stay valid when labels are refined, and the random draw ``u`` is fixed per company and
    landmark, so re-running with more Gazette data only *adds* stratum-1 companies.
    """
    out = settings.silver_dir / "sample.parquet"
    horizon = int(config["case_horizon_days"])
    frames = []
    for t0 in landmarks:
        pop = pl.read_parquet(settings.silver_dir / "population" / f"landmark={t0}.parquet")
        pop = pop.sort("company_number")
        rng = np.random.default_rng(int(config["seed"]) + t0.toordinal())
        screened = (pl.col("register_insolvency_days") <= horizon) | (
            pl.col("gazette_signal_days") <= horizon
        )
        rate = (
            pl.when(screened.fill_null(False))
            .then(pl.lit(float(config["case_rate"])))
            .otherwise(pl.lit(float(config["control_rate"])))
        )
        drawn = pop.with_columns(pl.Series("u", rng.random(pop.height)), rate.alias("rate"))
        frames.append(
            drawn.filter(pl.col("u") < pl.col("rate"))
            .with_columns(
                (1.0 / pl.col("rate")).alias("weight"),
                (pl.col("rate") == float(config["case_rate"])).alias("stratum_screened"),
            )
            .drop("u", "rate")
        )
    sampled = pl.concat(frames, how="diagonal_relaxed")
    out.parent.mkdir(parents=True, exist_ok=True)
    sampled.write_parquet(out, compression="zstd")
    summary = sampled.group_by("t0").agg(
        pl.len().alias("rows"),
        pl.col("stratum_screened").sum().alias("screened"),
        (pl.col("cause") == INSOLVENCY).sum().alias("insolvent_ever"),
        pl.col("weight").sum().round(0).alias("population"),
    )
    log.info("sample", summary=summary.sort("t0").to_dicts())
    return sampled


def financials(
    settings: Settings, sources: Sources, client: PoliteClient | None = None
) -> pl.DataFrame:
    sampled = pl.read_parquet(
        settings.silver_dir / "sample.parquet", columns=["company_number", "t0"]
    )
    index = pl.scan_parquet(settings.bronze_dir / "accounts_index" / "month=*.parquet")
    documents = latest_documents(index, sampled)
    documents.write_parquet(settings.silver_dir / "sample_documents.parquet")
    own = client is None
    client = client or PoliteClient(
        settings.raw_dir / ".http-cache", sources.user_agent, host_delays={CH_HOST: 0.0}
    )
    try:
        return fetch_financials(
            client, documents, settings.bronze_dir / "financials", settings.document_workers
        )
    finally:
        if own:
            client.close()


def gold(settings: Settings) -> Path:
    sampled = pl.scan_parquet(settings.silver_dir / "sample.parquet")
    documents = pl.scan_parquet(settings.silver_dir / "sample_documents.parquet").select(
        "company_number", "t0", "member", pl.col("made_up_date").alias("accounts_made_up")
    )
    parsed = pl.scan_parquet(settings.bronze_dir / "financials" / "part-*.parquet")
    split = pl.lit("other")
    for name, (start, end) in SPLITS.items():
        split = pl.when(pl.col("t0").is_between(start, end)).then(pl.lit(name)).otherwise(split)
    frame = (
        sampled.join(documents, on=["company_number", "t0"], how="left")
        .join(financial_features(parsed), on="member", how="left")
        .with_columns(
            pl.col("parse_ok").fill_null(False).alias("has_financials"),
            split.alias("split"),
            ((pl.col("cause") == INSOLVENCY) & (pl.col("time_days") <= 365)).alias("y_12m"),  # noqa: PLR2004
        )
        .collect()
    )
    out = settings.gold_dir / "observations.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out, compression="zstd")
    summary = frame.group_by("split").agg(
        pl.len().alias("rows"),
        pl.col("y_12m").sum().alias("insolvent_12m"),
        pl.col("has_financials").mean().round(3).alias("with_financials"),
    )
    log.info(
        "gold", rows=frame.height, columns=frame.width, summary=summary.sort("split").to_dicts()
    )
    (settings.gold_dir / "summary.json").write_text(
        json.dumps(summary.to_dicts(), default=str, indent=1)
    )
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the modelling dataset")
    parser.add_argument("stage", choices=["population", "sample", "financials", "gold", "all"])
    parser.add_argument("--landmarks", nargs="*", help="limit to these landmark dates")
    parser.add_argument("--force", action="store_true", help="rebuild cached populations")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    sources = load_sources(settings.configs_dir / "sources.yaml")
    landmarks = [d for d in sources.landmarks if not args.landmarks or str(d) in args.landmarks]
    config = yaml.safe_load((settings.configs_dir / "sample.yaml").read_text(encoding="utf-8"))
    if args.stage in ("population", "all"):
        for t0 in landmarks:
            build_population(settings, sources, t0, force=args.force)
    if args.stage in ("sample", "all"):
        sample(settings, landmarks, config)
    if args.stage in ("financials", "all"):
        financials(settings, sources)
    if args.stage in ("gold", "all"):
        gold(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
