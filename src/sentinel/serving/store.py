"""The serving store: one DuckDB file, sorted by company number, for millisecond lookups.

Live scoring needs, for one company: its latest register row (and the one before), its
accounts-filing history with document locations, any Gazette notices, and Bank Rate. DuckDB
builds the file out of core (it spills to disk instead of needing 25 million rows in RAM)
and its zone maps skip almost everything on a lookup by company number.

Raw rows are stored; the *same* Polars feature functions used in training turn them into
features at request time, so serving cannot drift from training (no train/serve skew).
"""

from __future__ import annotations

import argparse
import shutil
import threading
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.ingest.register import COLUMNS
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)
DB_NAME = "serving.duckdb"


def serving_dir(settings: Settings) -> Path:
    return settings.data_dir / "serving"


def _glob(path: Path) -> str:
    return path.as_posix()


def build(settings: Settings, memory_limit: str = "2GB") -> Path:
    """Write ``serving.duckdb`` from the lake (run after ingestion)."""
    out = serving_dir(settings)
    out.mkdir(parents=True, exist_ok=True)
    target = out / DB_NAME
    tmp = out / f"{DB_NAME}.tmp"
    tmp.unlink(missing_ok=True)
    snapshots = sorted((settings.bronze_dir / "register").glob("snapshot=*.parquet"))
    latest, previous = snapshots[-1], snapshots[-2]
    as_of = date.fromisoformat(latest.stem.split("=")[1])
    resolved = settings.silver_dir / "gazette" / "notices_resolved.parquet"
    notices = resolved if resolved.exists() else settings.bronze_dir / "gazette" / "notices.parquet"
    db = duckdb.connect(str(tmp))
    try:
        db.execute(f"SET memory_limit = '{memory_limit}'")
        db.execute(f"SET temp_directory = '{_glob(out / 'duckdb_tmp')}'")
        # build-time DDL from internal file paths and fixed table names only; every value a
        # *user* supplies (company number, search text) is a bound parameter in ServingStore
        columns = ", ".join(COLUMNS.values())
        index = _glob(settings.bronze_dir / "accounts_index" / "month=*.parquet")
        rates = _glob(settings.bronze_dir / "macro" / "bank_rate.parquet")
        statements = (
            f"CREATE TABLE register AS SELECT {columns} FROM read_parquet('{_glob(latest)}') ORDER BY company_number",
            "CREATE TABLE register_previous AS SELECT company_number, postcode, mort_charges, accounts_ref_month "
            f"FROM read_parquet('{_glob(previous)}') ORDER BY company_number",
            "CREATE TABLE accounts_index AS SELECT company_number, made_up_date, filed_month, format, size, member, "
            f"\"offset\", compressed_size, method FROM read_parquet('{index}') ORDER BY company_number",
            "CREATE TABLE notices AS SELECT company_number, company_name, published, kind "
            f"FROM read_parquet('{_glob(notices)}') WHERE company_number IS NOT NULL ORDER BY company_number",
            f"CREATE TABLE bank_rate AS SELECT * FROM read_parquet('{rates}') ORDER BY date",
            "CREATE TABLE manifest (key VARCHAR, value VARCHAR)",
        )
        for statement in statements:
            db.execute(statement)
        built_at = datetime.now(UTC).isoformat(timespec="seconds")
        db.execute(
            "INSERT INTO manifest VALUES ('as_of', ?), ('built_at', ?)",
            [as_of.isoformat(), built_at],
        )
        counts = {}
        for table in ("register", "accounts_index", "notices"):
            row = db.execute(f"SELECT count(*) FROM {table}").fetchone()
            counts[table] = int(row[0]) if row else 0
    finally:
        db.close()
    if target.exists():  # keep one previous store for a quick rollback (see docs/runbook.md)
        shutil.copy2(target, out / f"{DB_NAME}.prev")  # a copy: the live store never vanishes
    tmp.replace(target)
    log.info("serving_store", path=str(target), as_of=as_of.isoformat(), **counts)
    return target


class ServingStore:
    """Read-only point lookups (a fresh cursor per call, so it is safe across threads)."""

    def __init__(self, path: Path) -> None:
        self._db = duckdb.connect(str(path), read_only=True)
        self._lock = threading.Lock()
        manifest = dict(self._db.execute("SELECT key, value FROM manifest").fetchall())
        self.as_of = date.fromisoformat(manifest["as_of"])
        self.built_at = manifest["built_at"]

    def _query(self, sql: str, params: list[Any]) -> pl.DataFrame:
        with self._lock:
            cursor = self._db.cursor()
        try:
            frame = pl.from_arrow(cursor.execute(sql, params).to_arrow_table())
            assert isinstance(frame, pl.DataFrame)  # noqa: S101 - a table always converts to a frame
            return frame
        finally:
            cursor.close()

    def register(self, number: str) -> tuple[pl.DataFrame, pl.DataFrame]:
        current = self._query("SELECT * FROM register WHERE company_number = ?", [number])
        previous = self._query("SELECT * FROM register_previous WHERE company_number = ?", [number])
        return current, previous

    def accounts_index(self, number: str) -> pl.DataFrame:
        return self._query(
            "SELECT * FROM accounts_index WHERE company_number = ? ORDER BY made_up_date", [number]
        )

    def notices(self, number: str) -> pl.DataFrame:
        return self._query("SELECT * FROM notices WHERE company_number = ?", [number])

    def bank_rate(self) -> pl.DataFrame:
        return self._query("SELECT * FROM bank_rate ORDER BY date", [])

    def search(self, text: str, limit: int = 10) -> list[dict[str, Any]]:
        """Companies whose number matches, or whose name contains ``text`` (prefix first)."""
        term = text.strip().upper()
        if len(term) < 2:  # noqa: PLR2004
            return []
        frame = self._query(
            "SELECT company_number, company_name, status, postcode FROM register "
            "WHERE company_number = ? OR upper(company_name) LIKE ? "
            "ORDER BY (upper(company_name) LIKE ?) DESC, company_name LIMIT ?",
            [term, f"%{term}%", f"{term}%", limit],
        )
        return frame.to_dicts()

    def sample_active(self, n: int, seed: int) -> list[str]:
        """A repeatable, uniform random sample of active company numbers (load tests, evals).

        Ordered by a seeded hash rather than ``USING SAMPLE``: DuckDB samples the table
        before the WHERE filter (fewer rows than asked) and its reservoir favoured the first
        row groups, i.e. the oldest company numbers."""
        frame = self._query(
            "SELECT company_number FROM register WHERE status = 'Active' "
            "ORDER BY hash(company_number || ?), company_number LIMIT ?",
            [str(int(seed)), int(n)],
        )
        return [str(v) for v in frame["company_number"].to_list()]

    def close(self) -> None:
        self._db.close()


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Build the serving store").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    build(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
