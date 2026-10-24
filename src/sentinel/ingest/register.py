"""Companies House register snapshots → one Parquet file per snapshot date.

Each snapshot is the whole register (~5.5M companies) as it stood on that date: status,
accounts and confirmation-statement due dates, mortgage-charge counts, SIC codes. Reading
fields from the snapshot taken *on or before* an observation date is what makes features
point-in-time correct ("overdue on 1 May 2024", not "overdue according to today's file").

Disk and memory budget: the ZIP (~470 MB) is downloaded, its CSV (~2.5 GB) is streamed to
Parquet (~200 MB) without loading it into memory, and both are deleted afterwards.
"""

from __future__ import annotations

import argparse
import shutil
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.sources import Snapshot, Sources, load_sources
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)

# official CSV header → our column name (headers carry stray spaces in some years)
COLUMNS = {
    "CompanyNumber": "company_number",
    "CompanyName": "company_name",
    "RegAddress.PostCode": "postcode",
    "CompanyCategory": "category",
    "CompanyStatus": "status",
    "CountryOfOrigin": "country_of_origin",
    "IncorporationDate": "incorporation_date",
    "DissolutionDate": "dissolution_date",
    "Accounts.AccountRefDay": "accounts_ref_day",
    "Accounts.AccountRefMonth": "accounts_ref_month",
    "Accounts.NextDueDate": "accounts_next_due",
    "Accounts.LastMadeUpDate": "accounts_last_made_up",
    "Accounts.AccountCategory": "accounts_category",
    "Returns.NextDueDate": "returns_next_due",
    "Returns.LastMadeUpDate": "returns_last_made_up",
    "ConfStmtNextDueDate": "conf_stmt_next_due",
    "ConfStmtLastMadeUpDate": "conf_stmt_last_made_up",
    "Mortgages.NumMortCharges": "mort_charges",
    "Mortgages.NumMortOutstanding": "mort_outstanding",
    "Mortgages.NumMortPartSatisfied": "mort_part_satisfied",
    "Mortgages.NumMortSatisfied": "mort_satisfied",
    "SICCode.SicText_1": "sic_1",
    "SICCode.SicText_2": "sic_2",
    "PreviousName_1.CONDATE": "last_name_change",
}
DATE_COLUMNS = [
    "incorporation_date",
    "dissolution_date",
    "accounts_next_due",
    "accounts_last_made_up",
    "returns_next_due",
    "returns_last_made_up",
    "conf_stmt_next_due",
    "conf_stmt_last_made_up",
    "last_name_change",
]
INT_COLUMNS = [
    "accounts_ref_day",
    "accounts_ref_month",
    "mort_charges",
    "mort_outstanding",
    "mort_part_satisfied",
    "mort_satisfied",
]
_convert_lock = threading.Lock()  # one 2.5 GB CSV on disk at a time


def snapshot_path(settings: Settings, snapshot: Snapshot) -> Path:
    return settings.bronze_dir / "register" / f"snapshot={snapshot.date.isoformat()}.parquet"


def tidy(frame: pl.LazyFrame, *, keep_names: bool) -> pl.LazyFrame:
    """Rename, type and trim one snapshot (all columns arrive as text)."""
    renamed = frame.rename({c: c.strip() for c in frame.collect_schema().names()})
    present = [c for c in COLUMNS if c in renamed.collect_schema().names()]
    out = renamed.select([pl.col(c).alias(COLUMNS[c]) for c in present])
    missing = [name for c, name in COLUMNS.items() if c not in present]
    out = out.with_columns([pl.lit(None, dtype=pl.String).alias(name) for name in missing])
    out = out.with_columns(
        pl.col("company_number").str.strip_chars().str.to_uppercase(),
        *[pl.col(c).str.strptime(pl.Date, "%d/%m/%Y", strict=False) for c in DATE_COLUMNS],
        *[pl.col(c).str.strip_chars().cast(pl.Int32, strict=False) for c in INT_COLUMNS],
    )
    if not keep_names:  # names are only needed for display, from the latest snapshot
        out = out.drop("company_name")
    return out


def convert(zip_path: Path, out_path: Path, *, keep_names: bool) -> int:
    with _convert_lock:
        work = out_path.parent / f".{out_path.stem}.csv"
        with zipfile.ZipFile(zip_path) as archive:
            member = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
            with archive.open(member) as source, work.open("wb") as target:
                shutil.copyfileobj(source, target, length=1 << 22)
        try:
            frame = pl.scan_csv(work, infer_schema=False, encoding="utf8-lossy")
            tmp = out_path.with_suffix(".tmp")
            tidy(frame, keep_names=keep_names).sink_parquet(tmp, compression="zstd")
            tmp.replace(out_path)
        finally:
            work.unlink(missing_ok=True)
    rows = pl.scan_parquet(out_path).select(pl.len()).collect().item()
    log.info("register_snapshot", path=out_path.name, rows=rows)
    return int(rows)


def fetch_snapshot(
    client: PoliteClient, sources: Sources, settings: Settings, snapshot: Snapshot, *, latest: bool
) -> Path:
    out = snapshot_path(settings, snapshot)
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    zip_path = settings.raw_dir / "register" / f"BasicCompanyData-{snapshot.date}.zip"
    client.download(sources.snapshot_url(snapshot), zip_path)
    convert(zip_path, out, keep_names=latest)
    zip_path.unlink()  # the Parquet is the durable copy; the ZIP can be re-downloaded
    return out


def run(settings: Settings, only: list[str] | None = None) -> list[Path]:
    sources = load_sources(settings.configs_dir / "sources.yaml")
    snapshots = [s for s in sources.register_snapshots if not only or str(s.date) in only]
    latest = max(s.date for s in sources.register_snapshots)
    client = PoliteClient(settings.raw_dir / ".http-cache", sources.user_agent)
    try:
        with ThreadPoolExecutor(max_workers=settings.download_workers) as pool:
            jobs = [
                pool.submit(fetch_snapshot, client, sources, settings, s, latest=s.date == latest)
                for s in snapshots
            ]
            return [job.result() for job in jobs]
    finally:
        client.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Download register snapshots to Parquet")
    parser.add_argument("--only", nargs="*", help="snapshot dates, e.g. 2024-05-01")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    for path in run(settings, args.only):
        log.info("ready", path=str(path))


if __name__ == "__main__":  # pragma: no cover
    main()
