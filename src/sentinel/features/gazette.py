"""Gazette notices: resolve missing company numbers by name, and petition features.

About 4% of event notices and 36% of winding-up petitions show no company number in the
feed's snippet. They are matched on a normalised company name, but only when exactly one
company on the register carries that name; ambiguous names stay unmatched.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import polars as pl

from sentinel.features.pit import available_by, pit_window

_SUFFIXES = (
    (r"\bLIMITED\b", "LTD"),
    (r"\bPUBLIC LIMITED COMPANY\b", "PLC"),
    (r"\bCOMPANY\b", "CO"),
    (r"&", " AND "),
)
_PUNCT = re.compile(r"[^A-Z0-9 ]+")
_SPACES = re.compile(r"\s+")


def normalise_name(name: pl.Expr) -> pl.Expr:
    """Upper case, standard suffixes, no punctuation, no leading 'THE', single spaces."""
    out = name.str.to_uppercase()
    for pattern, replacement in _SUFFIXES:
        out = out.str.replace_all(pattern, replacement)
    out = out.str.replace_all(_PUNCT.pattern, " ").str.replace_all(r"^THE ", "")
    return out.str.replace_all(_SPACES.pattern, " ").str.strip_chars()


def name_index(snapshot_paths: list[Path]) -> pl.DataFrame:
    """Normalised name → company number, keeping only names that map to one company."""
    frames = [
        pl.scan_parquet(p).select("company_number", "company_name")
        for p in snapshot_paths
        if "company_name" in pl.scan_parquet(p).collect_schema().names()
    ]
    if not frames:
        return pl.DataFrame(schema={"name_key": pl.String, "matched_number": pl.String})
    names = (
        pl.concat(frames)
        .filter(pl.col("company_name").is_not_null())
        .select("company_number", normalise_name(pl.col("company_name")).alias("name_key"))
        .unique()
        .collect()
    )
    unique = names.group_by("name_key").agg(
        pl.col("company_number").n_unique().alias("n"), pl.col("company_number").first()
    )
    return unique.filter(pl.col("n") == 1).select(
        "name_key", pl.col("company_number").alias("matched_number")
    )


def resolve_numbers(notices: pl.DataFrame, names: pl.DataFrame) -> pl.DataFrame:
    """Fill missing company numbers by unique-name match; record how each was resolved."""
    keyed = notices.with_columns(normalise_name(pl.col("company_name")).alias("name_key"))
    return (
        keyed.join(names, on="name_key", how="left")
        .with_columns(
            pl.when(pl.col("company_number").is_not_null())
            .then(pl.lit("number"))
            .when(pl.col("matched_number").is_not_null())
            .then(pl.lit("name"))
            .otherwise(pl.lit("unmatched"))
            .alias("match"),
            pl.coalesce("company_number", "matched_number").alias("company_number"),
        )
        .drop("name_key", "matched_number")
    )


def gazette_features(notices: pl.LazyFrame, t0: date) -> pl.LazyFrame:
    """Winding-up petitions known at t0 (a petition is a signal, never the label)."""
    petitions = notices.filter(pl.col("company_number").is_not_null()).with_columns(
        pl.col("published").alias("available_from")
    )
    filed = petitions.filter(pl.col("kind") == "petition")
    dismissed = petitions.filter(pl.col("kind") == "petition_dismissed")
    ever = (
        available_by(filed, t0)
        .group_by("company_number")
        .agg(
            pl.len().alias("petitions_ever"),
            (pl.lit(t0) - pl.col("published").max()).dt.total_days().alias("days_since_petition"),
        )
    )
    last_year = (
        pit_window(filed, t0, 365).group_by("company_number").agg(pl.len().alias("petitions_12m"))
    )
    dismissed_year = (
        pit_window(dismissed, t0, 365)
        .group_by("company_number")
        .agg(pl.len().alias("petitions_dismissed_12m"))
    )
    return (
        ever.join(last_year, on="company_number", how="full", coalesce=True)
        .join(dismissed_year, on="company_number", how="full", coalesce=True)
        .with_columns(
            pl.col("petitions_ever").fill_null(0),
            pl.col("petitions_12m").fill_null(0),
            pl.col("petitions_dismissed_12m").fill_null(0),
        )
    )
