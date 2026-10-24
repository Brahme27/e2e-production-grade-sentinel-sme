"""Index of every electronically filed set of accounts, month by month.

Companies House names each file ``Prod<run>_<batch>_<company number>_<made-up date>.html``,
so the archive's table of contents alone says *who* filed accounts for *which period* in
*which month*. That gives filing-behaviour features (how late, how regular, year-end
changes) for every company on the register, without downloading a single document.
"""

from __future__ import annotations

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.ingest.http import FetchError, PoliteClient
from sentinel.ingest.remote_zip import list_members
from sentinel.ingest.sources import load_sources
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)

FILENAME = re.compile(r"_(?P<number>[A-Z0-9]{8})_(?P<made_up>\d{8})\.(?P<ext>html|xml)$", re.I)
CH_HOST = "download.companieshouse.gov.uk"


def index_path(settings: Settings, month: date) -> Path:
    return settings.bronze_dir / "accounts_index" / f"month={month:%Y-%m}.parquet"


def parse_members(
    month: date, url: str, members: list[tuple[str, int, int, int, int]]
) -> pl.DataFrame:
    rows = []
    for name, offset, compressed, size, method in members:
        match = FILENAME.search(name)
        if not match:
            continue
        rows.append(
            {
                "company_number": match["number"].upper(),
                "made_up_date": match["made_up"],
                "filed_month": month,
                "format": match["ext"].lower(),
                "member": name,
                "offset": offset,
                "compressed_size": compressed,
                "size": size,
                "method": method,
                "archive_url": url,
            }
        )
    return pl.DataFrame(rows).with_columns(
        pl.col("made_up_date").str.strptime(pl.Date, "%Y%m%d", strict=False)
    )


def index_month(client: PoliteClient, settings: Settings, url: str, month: date) -> Path | None:
    out = index_path(settings, month)
    if out.exists():
        return out
    try:
        members = list_members(client, url)
    except FetchError as exc:  # a month missing from the archive is logged, not fatal
        log.warning("accounts_month_missing", month=f"{month:%Y-%m}", error=str(exc))
        return None
    frame = parse_members(
        month,
        url,
        [(m.name, m.offset, m.compressed_size, m.size, m.method) for m in members],
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out, compression="zstd")
    log.info("accounts_month", month=f"{month:%Y-%m}", filings=frame.height)
    return out


def run(settings: Settings) -> list[Path]:
    sources = load_sources(settings.configs_dir / "sources.yaml")
    client = PoliteClient(
        settings.raw_dir / ".http-cache", sources.user_agent, host_delays={CH_HOST: 0.2}
    )
    months = sources.accounts_months.months()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [
                pool.submit(index_month, client, settings, sources.accounts_url(m), m)
                for m in months
            ]
            return [p for job in jobs if (p := job.result()) is not None]
    finally:
        client.close()


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Index monthly accounts archives").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    paths = run(settings)
    log.info("accounts_index_done", months=len(paths))


if __name__ == "__main__":  # pragma: no cover
    main()
