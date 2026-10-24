"""Outcomes per landmark: insolvency (cause 1), dissolution (cause 2) or censored (0).

Rules are in ADR 0002. In short, for every company in the landmark population:
- cause 1 at the earliest Gazette insolvency notice after t0, or, if none matched, at the
  midpoint of the snapshot interval in which the register first shows an insolvency status;
- cause 2 at the midpoint of the interval in which the company left the register;
- whichever comes first wins (ties go to insolvency); otherwise censored at the end of
  follow-up.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl

POPULATION_CATEGORY = "Private Limited Company"
ACTIVE_STATUSES = ("Active", "Active - Proposal to Strike off")
# register statuses that mean a formal insolvency procedure has started
INSOLVENCY_STATUS = (
    "liquidation",
    "administration",
    "voluntary arrangement",
    "receiver",
    "receivership",
    "insolvency",
)
EVENT_KINDS = ("administration", "cvl", "compulsory", "receivership")
CENSORED, INSOLVENCY, DISSOLUTION = 0, 1, 2


def is_insolvency_status(status: pl.Expr) -> pl.Expr:
    """True for formal procedures. "Live but Receiver Manager on at least one charge" is a
    receiver over one charged asset (often a property): the company itself trades on, so it
    is not an insolvency event."""
    lowered = status.str.to_lowercase()
    matches = pl.any_horizontal([lowered.str.contains(s, literal=True) for s in INSOLVENCY_STATUS])
    return matches & ~lowered.str.starts_with("live but")


def population(snapshot: pl.LazyFrame) -> pl.LazyFrame:
    """Companies at risk at this landmark: active private limited companies."""
    return snapshot.filter(
        (pl.col("category") == POPULATION_CATEGORY) & pl.col("status").is_in(ACTIVE_STATUSES)
    ).select("company_number")


def gazette_dates(notices: pl.DataFrame, kinds: tuple[str, ...]) -> pl.DataFrame:
    """Notice dates of the given kinds per company (numbers already resolved)."""
    return (
        notices.filter(pl.col("kind").is_in(kinds) & pl.col("company_number").is_not_null())
        .select("company_number", pl.col("published").alias("event_date"), "kind")
        .sort("event_date")
    )


def _midpoint(start: date, end: date) -> date:
    return date.fromordinal((start.toordinal() + end.toordinal()) // 2)


def register_transitions(
    at_risk: pl.DataFrame,
    later: list[tuple[date, Path]],
    t0: date,
    restrict: pl.Expr | None = None,
) -> pl.DataFrame:
    """For each company, the first later snapshot interval where it went insolvent or left."""
    unresolved = at_risk.select("company_number")
    found = []
    previous = t0
    for snap_date, path in later:
        snap = pl.scan_parquet(path).select("company_number", "status")
        if restrict is not None:  # read only the slice of the register being processed
            snap = snap.filter(restrict)
        joined = unresolved.lazy().join(snap, on="company_number", how="left").collect()
        gone = joined.filter(pl.col("status").is_null() | (pl.col("status") == "Dissolved"))
        insolvent = joined.filter(
            pl.col("status").is_not_null() & is_insolvency_status(pl.col("status"))
        )
        midpoint = _midpoint(previous, snap_date)
        found.append(
            pl.concat(
                [
                    gone.select("company_number", pl.lit(DISSOLUTION).alias("reg_cause")),
                    insolvent.select("company_number", pl.lit(INSOLVENCY).alias("reg_cause")),
                ]
            ).with_columns(pl.lit(midpoint).alias("reg_date"), pl.lit(snap_date).alias("seen_at"))
        )
        resolved = pl.concat([gone["company_number"], insolvent["company_number"]])
        unresolved = unresolved.join(resolved.to_frame(), on="company_number", how="anti")
        previous = snap_date
    return (
        pl.concat(found)
        if found
        else pl.DataFrame(
            schema={
                "company_number": pl.String,
                "reg_cause": pl.Int32,
                "reg_date": pl.Date,
                "seen_at": pl.Date,
            }
        )
    )


def _first_after(dates: pl.DataFrame, t0: date, end: date, name: str) -> pl.DataFrame:
    return (
        dates.filter((pl.col("event_date") > t0) & (pl.col("event_date") <= end))
        .group_by("company_number")
        .agg(
            pl.col("event_date").min().alias(f"{name}_date"),
            pl.col("kind").sort_by("event_date").first().alias(f"{name}_kind"),
        )
    )


def outcomes(
    at_risk: pl.DataFrame,
    notices: pl.DataFrame,
    later_snapshots: list[tuple[date, Path]],
    t0: date,
    end: date,
    *,
    restrict: pl.Expr | None = None,
) -> pl.DataFrame:
    """One row per company: time (days from t0), cause, event date and where it came from."""
    gazette = _first_after(gazette_dates(notices, EVENT_KINDS), t0, end, "gz")
    solvent = _first_after(gazette_dates(notices, ("mvl",)), t0, end, "mvl").drop("mvl_kind")
    transitions = register_transitions(at_risk, later_snapshots, t0, restrict)
    frame = (
        at_risk.select("company_number")
        .join(gazette, on="company_number", how="left")
        .join(solvent, on="company_number", how="left")
        .join(transitions, on="company_number", how="left")
    )
    # a register insolvency status is believed only if no members' (solvent) liquidation
    # explains it; the Gazette date wins over the register interval midpoint
    register_insolvency = (pl.col("reg_cause") == INSOLVENCY) & pl.col("mvl_date").is_null()
    insolvency_date = pl.coalesce(
        pl.col("gz_date"), pl.when(register_insolvency).then(pl.col("reg_date"))
    )
    # solvent exits: struck off / dissolved, or a members' voluntary liquidation
    dissolution_date = pl.min_horizontal(
        pl.when(pl.col("reg_cause") == DISSOLUTION).then(pl.col("reg_date")),
        pl.col("mvl_date"),
    )
    frame = frame.with_columns(
        insolvency_date.alias("insolvency_date"), dissolution_date.alias("exit_date")
    )
    is_insolvency = pl.col("insolvency_date").is_not_null() & (
        pl.col("exit_date").is_null() | (pl.col("insolvency_date") <= pl.col("exit_date"))
    )
    frame = frame.with_columns(
        pl.when(is_insolvency)
        .then(pl.lit(INSOLVENCY))
        .when(pl.col("exit_date").is_not_null())
        .then(pl.lit(DISSOLUTION))
        .otherwise(pl.lit(CENSORED))
        .alias("cause")
    )
    cause = pl.col("cause")
    event_date = (
        pl.when(cause == INSOLVENCY)
        .then(pl.col("insolvency_date"))
        .when(cause == DISSOLUTION)
        .then(pl.col("exit_date"))
        .otherwise(pl.lit(end))
    )
    source = (
        pl.when((cause == INSOLVENCY) & pl.col("gz_date").is_not_null())
        .then(pl.lit("gazette"))
        .when(cause == INSOLVENCY)
        .then(pl.lit("register"))
        .when((cause == DISSOLUTION) & (pl.col("exit_date") == pl.col("mvl_date")))
        .then(pl.lit("gazette_mvl"))
        .when(cause == DISSOLUTION)
        .then(pl.lit("register"))
        .otherwise(pl.lit("censored"))
    )

    def days_until(column: str) -> pl.Expr:
        return (pl.col(column) - pl.lit(t0)).dt.total_days()

    return (
        frame.with_columns(
            event_date.alias("event_date"), source.alias("label_source"), pl.lit(t0).alias("t0")
        )
        .with_columns(
            (pl.col("event_date") - pl.col("t0")).dt.total_days().alias("time_days"),
            # screening signals for the stratified sample (see dataset.sample): any sign of
            # a liquidation or administration, solvent or not, whatever the final label
            pl.when(pl.col("reg_cause") == INSOLVENCY)
            .then(days_until("reg_date"))
            .alias("register_insolvency_days"),
            pl.min_horizontal(days_until("gz_date"), days_until("mvl_date")).alias(
                "gazette_signal_days"
            ),
        )
        .select(
            "company_number",
            "t0",
            "cause",
            "time_days",
            "event_date",
            "gz_kind",
            "label_source",
            "register_insolvency_days",
            "gazette_signal_days",
        )
    )
