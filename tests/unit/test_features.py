"""Features: register, filing behaviour, Gazette, financial ratios, macro, sampling."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from sentinel.config import Settings
from sentinel.dataset import sample
from sentinel.features.filing import filing_features, filings
from sentinel.features.financial import financial_features, latest_documents
from sentinel.features.gazette import gazette_features, name_index, normalise_name, resolve_numbers
from sentinel.features.register import register_features, sic_section
from sentinel.ingest.macro import macro_features, parse_bank_rate, rate_on

T0 = date(2024, 5, 1)


def snap(**cols: list[object]) -> pl.LazyFrame:
    base: dict[str, list[object]] = {
        "company_number": ["A", "B"],
        "postcode": ["M1 1AA", "EH1 1AA"],
        "status": ["Active", "Active - Proposal to Strike off"],
        "incorporation_date": [date(2014, 5, 1), date(2023, 5, 1)],
        "accounts_category": ["", None],  # blank = micro entity in pre-2021 files
        "accounts_next_due": [date(2024, 9, 30), date(2024, 3, 31)],
        "accounts_last_made_up": [date(2022, 12, 31), None],
        "conf_stmt_next_due": [date(2024, 6, 1), None],
        "returns_next_due": [None, date(2024, 1, 1)],
        "mort_charges": [3, None],
        "mort_outstanding": [2, None],
        "mort_satisfied": [1, None],
        "sic_1": ["41100 - Development of building projects", "99999 - Dormant Company"],
        "last_name_change": [date(2023, 12, 1), None],
        "accounts_ref_month": [12, 3],
    }
    return pl.LazyFrame(base | cols)


# ---------------------------------------------------------------- register
def test_register_features_at_t0() -> None:
    previous = snap(
        postcode=["M1 1AA", "EH9 9ZZ"], mort_charges=[1, None], accounts_ref_month=[12, 6]
    )
    rows = {
        r["company_number"]: r
        for r in register_features(snap(), previous, T0).collect().iter_rows(named=True)
    }
    a, b = rows["A"], rows["B"]
    assert a["age_years"] == pytest.approx(10.0, abs=0.01)
    assert not a["accounts_overdue"] and a["accounts_overdue_days"] == 0
    assert b["accounts_overdue"] and b["accounts_overdue_days"] == 31  # due 31 Mar 2024
    assert b["confirmation_overdue_days"] == 121  # falls back to the old annual return date
    assert b["never_filed_accounts"] and b["strike_off_proposed"]
    assert a["sic_section"] == "F" and b["sic_section"] == "dormant"
    assert a["accounts_category"] == "micro entity" and b["accounts_category"] is None
    assert a["postcode_area"] == "M" and b["postcode_area"] == "EH"
    assert a["name_changed_12m"] and not b["name_changed_12m"]
    assert (a["charges_added"], a["office_moved"], a["year_end_changed"]) == (2, False, False)
    assert (b["office_moved"], b["year_end_changed"]) == (True, True)
    first = register_features(snap(), None, T0).collect()  # the first landmark has no "before"
    assert first["office_moved"].null_count() == 2


def test_sic_sections() -> None:
    codes = pl.DataFrame({"c": ["01110", "47110", "64209", "86101", "99999", None]})
    assert codes.select(sic_section(pl.col("c"))).to_series().to_list() == [
        "A",
        "G",
        "K",
        "Q",
        "dormant",
        "unknown",
    ]


# ---------------------------------------------------------------- filing behaviour
def index_rows(rows: list[tuple[str, date, date]]) -> pl.LazyFrame:
    return pl.LazyFrame(
        {
            "company_number": [r[0] for r in rows],
            "made_up_date": [r[1] for r in rows],
            "filed_month": [r[2] for r in rows],
            "format": ["html"] * len(rows),
            "size": [1000] * len(rows),
        }
    )


def test_lateness_is_judged_by_month() -> None:
    filed = filings(
        index_rows(
            [
                ("A", date(2023, 3, 31), date(2023, 12, 1)),  # due 31 Dec: on time
                ("B", date(2023, 3, 31), date(2024, 1, 1)),  # a month late
            ]
        )
    ).collect()
    assert filed.sort("company_number")["late"].to_list() == [False, True]


def test_amended_old_accounts_do_not_count_as_a_recent_filing() -> None:
    filed = filings(
        index_rows(
            [
                ("A", date(2020, 12, 31), date(2021, 4, 1)),  # first filed, outside the window
                ("A", date(2020, 12, 31), date(2023, 6, 1)),  # amended inside the window
            ]
        )
    )
    assert filing_features(filed, T0).collect().height == 0


def test_filing_history_features() -> None:
    filed = filings(
        index_rows(
            [
                ("A", date(2017, 12, 31), date(2018, 9, 1)),  # outside the 3-year window
                ("A", date(2020, 12, 31), date(2021, 9, 1)),
                ("A", date(2021, 12, 31), date(2022, 11, 1)),  # late
                ("A", date(2023, 6, 30), date(2024, 3, 1)),  # 18-month period: year-end moved
                ("A", date(2023, 12, 31), date(2024, 9, 1)),  # filed after t0: invisible
            ]
        )
    )
    row = filing_features(filed, T0).collect().row(0, named=True)
    assert row["filings_3y"] == 3  # the same window at every landmark and when serving
    assert "filings_total" not in row
    assert row["late_filings_3y"] == 1 and not row["last_filing_late"]
    assert row["last_made_up"] == date(2023, 6, 30)
    assert row["irregular_period"]  # 546 days between balance sheets
    assert row["days_since_last_filing"] == (T0 - date(2024, 3, 31)).days


# ---------------------------------------------------------------- gazette
def test_name_normalisation_and_unique_matching(tmp_path: Path) -> None:
    names = pl.DataFrame(
        {"n": ["The Acme Widgets Limited", "ACME WIDGETS LTD.", "Smith & Sons Ltd"]}
    )
    keys = names.select(normalise_name(pl.col("n"))).to_series().to_list()
    assert keys[0] == keys[1] == "ACME WIDGETS LTD"
    assert keys[2] == "SMITH AND SONS LTD"
    path = tmp_path / "snap.parquet"
    pl.DataFrame(
        {
            "company_number": ["01", "02", "03", "04"],
            "company_name": ["ACME WIDGETS LIMITED", "TWIN LTD", "TWIN LIMITED", "SOLO LTD"],
        }
    ).write_parquet(path)
    index = name_index([path])
    notices = pl.DataFrame(
        {
            "company_number": [None, None, "09", None],
            "company_name": ["Acme Widgets Ltd", "Twin Ltd", "Anything", "Nobody Ltd"],
            "published": [T0] * 4,
            "kind": ["petition"] * 4,
        }
    )
    resolved = resolve_numbers(notices, index)
    assert resolved["company_number"].to_list() == ["01", None, "09", None]  # "TWIN" is ambiguous
    assert resolved["match"].to_list() == ["name", "unmatched", "number", "unmatched"]


def test_petition_features_respect_t0() -> None:
    notices = pl.LazyFrame(
        {
            "company_number": ["A", "A", "A", "B"],
            "published": [date(2022, 1, 1), date(2024, 2, 1), date(2024, 6, 1), date(2024, 3, 1)],
            "kind": ["petition", "petition", "petition", "petition_dismissed"],
        }
    )
    rows = {
        r["company_number"]: r
        for r in gazette_features(notices, T0).collect().iter_rows(named=True)
    }
    assert rows["A"]["petitions_ever"] == 2 and rows["A"]["petitions_12m"] == 1  # June 2024 unseen
    assert rows["A"]["days_since_petition"] == (T0 - date(2024, 2, 1)).days
    assert rows["B"]["petitions_dismissed_12m"] == 1 and rows["B"]["petitions_ever"] == 0


# ---------------------------------------------------------------- financial ratios
def test_financial_ratios_and_trends() -> None:
    parsed = pl.LazyFrame(
        {
            "member": ["m"],
            "fixed_assets": [10_000.0],
            "current_assets": [30_000.0],
            "creditors_within_1y": [40_000.0],
            "cash": [5_000.0],
            "cash_prior": [10_000.0],
            "net_current_assets": [-10_000.0],
            "net_assets": [-2_000.0],
            "net_assets_prior": [3_000.0],
            "equity": [None],
            "equity_prior": [None],
            "fixed_assets_prior": [8_000.0],
            "current_assets_prior": [32_000.0],
            "creditors_within_1y_prior": [20_000.0],
            "total_assets_less_cl_prior": [None],
            "retained_earnings": [-2_100.0],
            "turnover": [None],
            "employees": [3.0],
            **{
                f: [None]
                for f in (
                    "debtors",
                    "trade_debtors",
                    "inventories",
                    "creditors_after_1y",
                    "trade_creditors",
                    "bank_borrowings",
                    "total_assets_less_cl",
                    "provisions",
                    "share_capital",
                    "profit_loss",
                )
            },
        }
    )
    row = financial_features(parsed).collect().row(0, named=True)
    assert row["total_assets"] == 40_000.0
    # nothing tagged: unknown, not zero; only the identity tagged: use it
    thin = parsed.with_columns(
        pl.lit(None, dtype=pl.Float64).alias("fixed_assets"),
        pl.lit(None, dtype=pl.Float64).alias("current_assets"),
    )
    assert financial_features(thin).collect()["total_assets"][0] is None
    micro = thin.with_columns(pl.lit(25_000.0).alias("total_assets_less_cl"))
    assert financial_features(micro).collect()["total_assets"][0] == 65_000.0
    assert row["current_ratio"] == pytest.approx(0.75)
    assert row["net_worth_to_assets"] == pytest.approx(-0.05)
    assert row["negative_net_worth"] and row["turned_negative"]
    assert row["cash_change_pct"] == pytest.approx(-0.5)
    assert row["short_debt_change_pct"] == pytest.approx(1.0)
    assert row["asset_growth"] == pytest.approx(0.0)
    assert not row["reports_turnover"]


def test_latest_document_prefers_newest_period_then_latest_refiling() -> None:
    index = pl.LazyFrame(
        {
            "company_number": ["A", "A", "A", "A"],
            "made_up_date": [
                date(2022, 12, 31),
                date(2023, 12, 31),
                date(2023, 12, 31),
                date(2024, 12, 31),
            ],
            "filed_month": [date(2023, 9, 1), date(2024, 1, 1), date(2024, 3, 1), date(2025, 2, 1)],
            "member": ["old", "first", "amended", "future"],
        }
    )
    docs = latest_documents(index, pl.DataFrame({"company_number": ["A"], "t0": [T0]}))
    assert docs["member"].to_list() == ["amended"]


# ---------------------------------------------------------------- macro
def test_bank_rate_parsing_and_lookup() -> None:
    html = "<tr><td>03 Aug 23</td><td>5.25</td></tr><tr><td>22 Jun 23</td><td>5.00</td></tr>"
    rates = parse_bank_rate(html)
    assert rate_on(rates, date(2023, 8, 1)) == 5.0
    assert macro_features(rates, date(2024, 7, 1)) == {
        "bank_rate": 5.25,
        "bank_rate_change_12m": 0.25,
    }
    with pytest.raises(ValueError, match="layout"):
        parse_bank_rate("<html>changed</html>")


# ---------------------------------------------------------------- sampling
def test_stratified_sample_keeps_screened_and_weights_the_rest(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    folder = settings.silver_dir / "population" / f"landmark={T0}"
    folder.mkdir(parents=True)
    n = 20_000
    rng = np.random.default_rng(0)
    screened = rng.random(n) < 0.01
    pl.DataFrame(
        {
            "company_number": [f"{i:08d}" for i in range(n)],
            "t0": [T0] * n,
            "cause": [1 if s else 0 for s in screened],
            "time_days": [200] * n,
            "register_insolvency_days": [200 if s else None for s in screened],
            "gazette_signal_days": [None] * n,
        }
    ).write_parquet(folder / "part-0.parquet")
    config = {"seed": 1, "case_horizon_days": 730, "case_rate": 1.0, "control_rate": 0.05}
    drawn = sample(settings, [T0], config)
    assert drawn.filter(pl.col("stratum_screened")).height == int(screened.sum())  # all kept
    assert drawn["weight"].sum() == pytest.approx(n, rel=0.05)  # weights recover the population
    again = sample(settings, [T0], config)
    assert again["company_number"].to_list() == drawn["company_number"].to_list()  # reproducible
