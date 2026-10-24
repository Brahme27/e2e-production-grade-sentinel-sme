"""Fetch a handful of real iXBRL filings (public records) as parser test fixtures.

Picks documents across the size range (dormant micro-entity → full accounts) from the
accounts indexes already built, and stores them gzipped under tests/fixtures/ixbrl/.
Run once: ``uv run python scripts/fetch_fixtures.py``.
"""

from __future__ import annotations

import gzip
import sys

import polars as pl

from sentinel.config import PROJECT_ROOT, get_settings
from sentinel.ingest.accounts_index import CH_HOST
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.remote_zip import Member, read_member
from sentinel.ingest.sources import load_sources

QUANTILES = (0.02, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.85, 0.93, 0.98)


def main() -> None:
    settings = get_settings()
    sources = load_sources(settings.configs_dir / "sources.yaml")
    months = sorted((settings.bronze_dir / "accounts_index").glob("month=*.parquet"))
    if not months:
        sys.exit(
            "build some accounts indexes first: uv run python -m sentinel.ingest.accounts_index"
        )
    picks = []
    for path in (months[0], months[-1]):  # oldest and newest indexed month
        frame = pl.read_parquet(path).filter(pl.col("format") == "html").sort("size")
        picks += [frame.row(int(q * (frame.height - 1)), named=True) for q in QUANTILES[::2]]
    out_dir = PROJECT_ROOT / "tests" / "fixtures" / "ixbrl"
    out_dir.mkdir(parents=True, exist_ok=True)
    client = PoliteClient(
        settings.raw_dir / ".http-cache", sources.user_agent, host_delays={CH_HOST: 0.5}
    )
    try:
        for row in picks:
            member = Member(
                row["member"], row["offset"], row["compressed_size"], row["size"], row["method"]
            )
            data = read_member(client, row["archive_url"], member)
            (out_dir / f"{row['company_number']}_{row['made_up_date']}.html.gz").write_bytes(
                gzip.compress(data)
            )
            print(row["company_number"], row["made_up_date"], row["size"])
    finally:
        client.close()


if __name__ == "__main__":
    main()
