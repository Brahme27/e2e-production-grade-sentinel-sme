"""Register features at t0, read only from the snapshot dated t0 (and the one before it).

Due dates, charge counts and status in a snapshot are exactly what a credit analyst would
have seen on that day, which makes them point-in-time correct by construction.
"""

from __future__ import annotations

from datetime import date

import polars as pl

# SIC 2007 division (first two digits) → section letter
SIC_SECTIONS: tuple[tuple[int, int, str], ...] = (
    (1, 3, "A"),
    (5, 9, "B"),
    (10, 33, "C"),
    (35, 35, "D"),
    (36, 39, "E"),
    (41, 43, "F"),
    (45, 47, "G"),
    (49, 53, "H"),
    (55, 56, "I"),
    (58, 63, "J"),
    (64, 66, "K"),
    (68, 68, "L"),
    (69, 75, "M"),
    (77, 82, "N"),
    (84, 84, "O"),
    (85, 85, "P"),
    (86, 88, "Q"),
    (90, 93, "R"),
    (94, 96, "S"),
    (97, 98, "T"),
    (99, 99, "U"),
)
DORMANT_SIC = "99999"


DIVISION_TO_SECTION = {
    d: letter for low, high, letter in SIC_SECTIONS for d in range(low, high + 1)
}


def sic_section(code: pl.Expr) -> pl.Expr:
    division = code.str.slice(0, 2).cast(pl.Int32, strict=False)
    section = division.replace_strict(
        DIVISION_TO_SECTION, default="unknown", return_dtype=pl.String
    )
    return pl.when(code == DORMANT_SIC).then(pl.lit("dormant")).otherwise(section)


def _days(later: pl.Expr | date, earlier: pl.Expr | date) -> pl.Expr:
    later_e = pl.lit(later) if isinstance(later, date) else later
    earlier_e = pl.lit(earlier) if isinstance(earlier, date) else earlier
    return (later_e - earlier_e).dt.total_days()


def register_features(at_t0: pl.LazyFrame, previous: pl.LazyFrame | None, t0: date) -> pl.LazyFrame:
    """One row per company in the t0 snapshot."""
    sic_code = pl.col("sic_1").str.extract(r"^(\d{4,5})", 1)
    accounts_overdue = _days(t0, pl.col("accounts_next_due"))
    conf_due = pl.coalesce(pl.col("conf_stmt_next_due"), pl.col("returns_next_due"))
    conf_overdue = _days(t0, conf_due)
    out = at_t0.select(
        "company_number",
        (_days(t0, pl.col("incorporation_date")) / 365.25).alias("age_years"),
        # Companies House files before mid-2021 left micro-entity accounts blank (1.2m blank
        # in 2020-05, none from 2021-10, when 1.36m "MICRO ENTITY" appear)
        pl.col("accounts_category")
        .str.to_lowercase()
        .replace("", "micro entity")
        .alias("accounts_category"),
        (accounts_overdue > 0).alias("accounts_overdue"),
        accounts_overdue.clip(lower_bound=0).alias("accounts_overdue_days"),
        (conf_overdue > 0).alias("confirmation_overdue"),
        conf_overdue.clip(lower_bound=0).alias("confirmation_overdue_days"),
        _days(t0, pl.col("accounts_last_made_up")).alias("days_since_accounts_made_up"),
        pl.col("accounts_last_made_up").is_null().alias("never_filed_accounts"),
        pl.col("mort_charges").fill_null(0).alias("charges_total"),
        pl.col("mort_outstanding").fill_null(0).alias("charges_outstanding"),
        pl.col("mort_satisfied").fill_null(0).alias("charges_satisfied"),
        (pl.col("status") == "Active - Proposal to Strike off").alias("strike_off_proposed"),
        sic_section(sic_code).alias("sic_section"),
        sic_code.str.slice(0, 2).fill_null("00").alias("sic_division"),
        pl.col("postcode")
        .str.extract(r"^([A-Z]{1,2})", 1)
        .fill_null("unknown")
        .alias("postcode_area"),
        (
            pl.col("last_name_change").is_not_null()
            & (_days(t0, pl.col("last_name_change")) <= 365)  # noqa: PLR2004
        ).alias("name_changed_12m"),
        pl.col("accounts_ref_month").alias("year_end_month"),
        pl.col("postcode"),
    )
    if previous is None:  # the first landmark has no earlier snapshot to compare with
        return out.with_columns(
            pl.lit(None, dtype=pl.Boolean).alias("office_moved"),
            pl.lit(None, dtype=pl.Int32).alias("charges_added"),
            pl.lit(None, dtype=pl.Boolean).alias("year_end_changed"),
        ).drop("postcode")
    before = previous.select(
        "company_number",
        pl.col("postcode").alias("postcode_before"),
        pl.col("mort_charges").fill_null(0).alias("charges_before"),
        pl.col("accounts_ref_month").alias("year_end_month_before"),
    )
    return (
        out.join(before, on="company_number", how="left")
        .with_columns(
            (pl.col("postcode") != pl.col("postcode_before")).alias("office_moved"),
            (pl.col("charges_total") - pl.col("charges_before")).alias("charges_added"),
            (pl.col("year_end_month") != pl.col("year_end_month_before")).alias("year_end_changed"),
        )
        .drop("postcode", "postcode_before", "charges_before", "year_end_month_before")
    )
