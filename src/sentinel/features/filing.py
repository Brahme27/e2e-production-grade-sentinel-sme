"""Filing behaviour from the accounts index: how late, how regular, what kind of accounts.

For small companies these signals often say more than the numbers in the accounts: firms
in trouble file late, stretch their year-end, and switch to thinner accounts. Every filing
becomes available at the end of the month whose archive contains it (ADR 0003).
"""

from __future__ import annotations

from datetime import date

import polars as pl

from sentinel.features.pit import available_by, pit_window

YEAR_MIN, YEAR_MAX = 350, 380  # a normal 12-month accounting period
# Every filing feature looks back exactly this far, at every landmark and when serving. The
# accounts index starts in May 2018, so a window longer than the history available at the
# first landmark would make early landmarks look like companies that rarely file.
LOOKBACK_DAYS = 3 * 365


def filings(index: pl.LazyFrame) -> pl.LazyFrame:
    """Index rows → one row per filing with its availability date and lateness.

    Filings are dated only to the month, so lateness compares *months*: a filing is late if
    it arrived in a month after the one containing its deadline (9 calendar months after
    the balance-sheet date). Comparing day counts would flag on-time filers as late.
    """
    deadline = pl.col("made_up_date").dt.offset_by("9mo")
    return (
        index.select("company_number", "made_up_date", "filed_month", "format", "size")
        .with_columns(
            pl.col("filed_month").dt.month_end().alias("available_from"),
            (pl.col("filed_month") > deadline.dt.truncate("1mo")).alias("late"),
            (pl.col("filed_month").dt.month_end() - deadline)
            .dt.total_days()
            .alias("days_after_deadline"),
        )
        .with_columns(
            (pl.col("available_from") - pl.col("made_up_date")).dt.total_days().alias("lag_days")
        )
    )


def filing_features(filed: pl.LazyFrame, t0: date) -> pl.LazyFrame:
    """One row per company with an electronic filing in the LOOKBACK_DAYS before t0."""
    # a period filed twice (amended accounts) counts once: its FIRST filing sets lateness,
    # so de-duplicate over everything known before applying the window (an amendment inside
    # the window to accounts first filed before it must not look like a new filing)
    first_filings = (
        available_by(filed, t0)
        .sort("company_number", "made_up_date", "available_from")
        .unique(subset=["company_number", "made_up_date"], keep="first", maintain_order=True)
    )
    known = pit_window(first_filings, t0, LOOKBACK_DAYS)
    history = known.group_by("company_number").agg(
        pl.col("made_up_date").last().alias("last_made_up"),
        pl.col("available_from").last().alias("last_filed"),
        pl.col("lag_days").last().alias("last_lag_days"),
        pl.col("late").last().alias("last_filing_late"),
        pl.col("days_after_deadline").last().clip(lower_bound=0).alias("last_days_late"),
        pl.col("size").last().alias("last_doc_bytes"),
        (pl.col("format").last() == "html").alias("last_is_ixbrl"),
        pl.col("lag_days").tail(3).mean().alias("mean_lag_days_last3"),
        pl.col("made_up_date").diff().dt.total_days().last().alias("last_period_days"),
        pl.len().alias("filings_3y"),
        pl.col("late").sum().alias("late_filings_3y"),
        pl.col("lag_days").max().alias("max_lag_days_3y"),
    )
    return history.with_columns(
        (pl.lit(t0) - pl.col("last_filed")).dt.total_days().alias("days_since_last_filing"),
        (
            pl.col("last_period_days").is_not_null()
            & ~pl.col("last_period_days").is_between(YEAR_MIN, YEAR_MAX)
        ).alias("irregular_period"),
    ).drop("last_filed")
