"""Bank of England official Bank Rate history → ``bronze/macro/bank_rate.parquet``.

Read from the Bank's public Bank Rate page (an HTML table of every change since 1975). The
IADB CSV endpoint would be easier, but the Bank's robots.txt disallows it.
"""

from __future__ import annotations

import argparse
import re
from datetime import date, datetime

import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.sources import load_sources
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)
ROW = re.compile(
    r"<td[^>]*>\s*(\d{1,2} [A-Za-z]{3} \d{2})\s*</td>\s*<td[^>]*>\s*([0-9.]+)\s*</td>", re.S
)


def parse_bank_rate(html: str) -> pl.DataFrame:
    rows = [
        {"date": datetime.strptime(day, "%d %b %y").date(), "bank_rate": float(rate)}
        for day, rate in ROW.findall(html)
    ]
    if not rows:
        raise ValueError("no Bank Rate rows found: has the page layout changed?")
    return pl.DataFrame(rows).sort("date").unique(subset="date", keep="last")


def rate_on(rates: pl.DataFrame, day: date) -> float:
    """The Bank Rate in force on ``day`` (the last change on or before it)."""
    known = rates.filter(pl.col("date") <= day)
    return float(known.sort("date")["bank_rate"][-1])


def macro_features(rates: pl.DataFrame, t0: date) -> dict[str, float]:
    year_ago = date(t0.year - 1, t0.month, min(t0.day, 28))
    now = rate_on(rates, t0)
    return {"bank_rate": now, "bank_rate_change_12m": now - rate_on(rates, year_ago)}


def run(settings: Settings) -> pl.DataFrame:
    sources = load_sources(settings.configs_dir / "sources.yaml")
    client = PoliteClient(settings.raw_dir / ".http-cache", sources.user_agent)
    try:
        html = client.get(sources.boe_bank_rate_url).content.decode("utf-8", "replace")
    finally:
        client.close()
    rates = parse_bank_rate(html)
    out = settings.bronze_dir / "macro" / "bank_rate.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    rates.write_parquet(out)
    log.info("bank_rate", changes=rates.height, latest=str(rates["date"].max()))
    return rates


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Download Bank Rate history").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    run(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
