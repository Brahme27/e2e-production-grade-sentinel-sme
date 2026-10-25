"""Financial features: fetch each sampled company's latest accounts known at t0, parse them,
and turn the figures into ratios, trends and missingness flags.

Documents are fetched once each (many rows share a filing), in parallel, with parsed results
check-pointed every few thousand documents so a stopped run resumes where it left off.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import polars as pl

from sentinel.features.pit import available_by
from sentinel.ingest.http import FetchError, PoliteClient
from sentinel.ingest.remote_zip import Member, read_member
from sentinel.log import get_logger
from sentinel.parse.ixbrl import FIELDS, canonical, parse_document

log = get_logger(__name__)
BATCH = 2000
MAX_DOCUMENT_BYTES = (
    15_000_000  # uncompressed; a laptop parsing 8 at once must not run out of memory
)


def latest_documents(index: pl.LazyFrame, wanted: pl.DataFrame) -> pl.DataFrame:
    """For each (company, t0) row, its newest accounts known at t0.

    "Newest" means the latest balance-sheet date among filings available by t0; if that
    period was filed twice (amended accounts), the later filing wins.
    """
    docs = index.with_columns(pl.col("filed_month").dt.month_end().alias("available_from"))
    frames = []
    for t0 in wanted["t0"].unique().sort().to_list():
        companies = wanted.filter(pl.col("t0") == t0).select("company_number").lazy()
        latest = (
            available_by(docs.join(companies, on="company_number", how="semi"), t0)
            .sort("made_up_date", "available_from")
            .group_by("company_number", maintain_order=True)
            .last()
            .collect()
        )
        frames.append(latest.with_columns(pl.lit(t0).alias("t0")))
    return pl.concat(frames) if frames else pl.DataFrame()


def _parse_one(client: PoliteClient, row: dict[str, Any]) -> dict[str, Any]:
    member = Member(
        row["member"], row["offset"], row["compressed_size"], row["size"], row["method"]
    )
    out: dict[str, Any] = {"member": row["member"], "parse_ok": False}
    if row["size"] > MAX_DOCUMENT_BYTES:  # full accounts of a large group: out of SME scope
        log.warning("document_skipped", member=row["member"], mb=round(row["size"] / 1e6, 1))
        return out
    try:
        facts = parse_document(read_member(client, row["archive_url"], member))
    except (FetchError, ValueError, OSError, MemoryError) as exc:
        log.warning("document_failed", member=row["member"], error=str(exc)[:200])
        return out
    fields = canonical(facts, row["made_up_date"])
    out.update(fields)
    out["parse_ok"] = True
    out["facts"] = len(facts)
    return out


def fetch_financials(
    client: PoliteClient, documents: pl.DataFrame, out_dir: Path, workers: int
) -> pl.DataFrame:
    """Parse every distinct document once; resumable via Parquet parts in ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    done = {
        m
        for part in out_dir.glob("part-*.parquet")
        for m in pl.read_parquet(part, columns=["member"])["member"].to_list()
    }
    todo = documents.unique(subset="member").filter(~pl.col("member").is_in(list(done)))
    rows = todo.to_dicts()
    log.info("financials_todo", documents=len(rows), already=len(done))
    start = len(list(out_dir.glob("part-*.parquet")))
    for i in range(0, len(rows), BATCH):
        batch = rows[i : i + BATCH]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            parsed = list(pool.map(lambda r: _parse_one(client, r), batch))
        schema = {"member": pl.String, "parse_ok": pl.Boolean, "facts": pl.Int64} | {
            f + sfx: pl.Float64 for f in FIELDS for sfx in ("", "_prior")
        }
        pl.DataFrame(parsed, schema=schema).write_parquet(
            out_dir / f"part-{start + i // BATCH:05d}.parquet"
        )
        log.info("financials_batch", done=i + len(batch), of=len(rows))
    return pl.concat([pl.read_parquet(p) for p in sorted(out_dir.glob("part-*.parquet"))])


# ------------------------------------------------------------------ ratios
def _div(a: pl.Expr, b: pl.Expr) -> pl.Expr:
    return pl.when(b.abs() > 0).then(a / b).otherwise(None)


def _total_assets(suffix: str) -> pl.Expr:
    """Fixed + current assets when either is tagged; otherwise the balance-sheet identity
    (total assets less current liabilities) + current liabilities, which micro-entity
    accounts usually tag; otherwise unknown. Never 0 for "nothing tagged": that read as an
    empty balance sheet for 11% of filings and made net worth look negative."""
    fixed, current = pl.col(f"fixed_assets{suffix}"), pl.col(f"current_assets{suffix}")
    parts = (
        pl.when(fixed.is_null() & current.is_null())
        .then(None)
        .otherwise(fixed.fill_null(0.0) + current.fill_null(0.0))
    )
    identity = pl.col(f"total_assets_less_cl{suffix}") + pl.col(f"creditors_within_1y{suffix}")
    return pl.coalesce(parts, identity)


def financial_features(parsed: pl.LazyFrame) -> pl.LazyFrame:
    """Ratios in the spirit of Taffler (UK) and Altman Z'' (private firms), plus trends."""
    c = pl.col
    total_assets = _total_assets("")
    total_assets_prior = _total_assets("_prior")
    net_worth = pl.coalesce(c("net_assets"), c("equity"))
    net_worth_prior = pl.coalesce(c("net_assets_prior"), c("equity_prior"))
    return parsed.with_columns(
        total_assets.alias("total_assets"),
        net_worth.alias("net_worth"),
        (total_assets.abs() + 1).log10().alias("log_total_assets"),
        _div(c("current_assets"), c("creditors_within_1y")).alias("current_ratio"),
        _div(c("cash"), c("creditors_within_1y")).alias("cash_ratio"),
        _div(c("creditors_within_1y"), total_assets).alias("short_debt_to_assets"),
        _div(net_worth, total_assets).alias("net_worth_to_assets"),
        _div(c("net_current_assets"), total_assets).alias("working_capital_to_assets"),
        _div(c("retained_earnings"), total_assets).alias("retained_earnings_to_assets"),
        _div(c("cash"), total_assets).alias("cash_to_assets"),
        (net_worth < 0).alias("negative_net_worth"),
        ((net_worth < 0) & (net_worth_prior >= 0)).alias("turned_negative"),
        (net_worth - net_worth_prior).alias("net_worth_change"),
        _div(net_worth - net_worth_prior, net_worth_prior.abs()).alias("net_worth_change_pct"),
        _div(c("cash") - c("cash_prior"), c("cash_prior").abs()).alias("cash_change_pct"),
        _div(
            c("creditors_within_1y") - c("creditors_within_1y_prior"),
            c("creditors_within_1y_prior").abs(),
        ).alias("short_debt_change_pct"),
        _div(total_assets - total_assets_prior, total_assets_prior.abs()).alias("asset_growth"),
        c("turnover").is_not_null().alias("reports_turnover"),
        c("employees").alias("employees"),
        pl.sum_horizontal([c(f).is_not_null().cast(pl.Int32) for f in FIELDS]).alias(
            "fields_reported"
        ),
    )
