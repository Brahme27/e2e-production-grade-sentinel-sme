"""Labels (ADR 0002) and point-in-time joins (ADR 0003) on synthetic company timelines."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl

from sentinel.features.pit import pit_latest, pit_window
from sentinel.labels.outcomes import (
    CENSORED,
    DISSOLUTION,
    INSOLVENCY,
    is_insolvency_status,
    outcomes,
    population,
)

T0 = date(2023, 1, 1)
MID = date(2023, 7, 1)
LATE = date(2024, 1, 1)
END = date(2024, 1, 1)


def snapshot(tmp_path: Path, day: date, rows: dict[str, str]) -> tuple[date, Path]:
    path = tmp_path / f"snapshot={day}.parquet"
    pl.DataFrame(
        {
            "company_number": list(rows),
            "status": list(rows.values()),
            "category": ["Private Limited Company"] * len(rows),
        }
    ).write_parquet(path)
    return day, path


def notice(number: str, day: date, kind: str) -> dict[str, object]:
    return {"company_number": number, "published": day, "kind": kind}


def test_outcome_rules_on_a_synthetic_register(tmp_path: Path) -> None:
    at_t0 = {c: "Active" for c in "ABCDEFGH"}
    later = [
        snapshot(
            tmp_path,
            MID,
            {
                "A": "Liquidation",
                "B": "Liquidation",  # register only: no Gazette notice matched
                # C is gone: struck off
                "D": "Liquidation",  # ...but a members' (solvent) liquidation explains it
                "E": "Active",
                # F is gone, but a CVL notice came first
                "G": "Active",
                "H": "Live but Receiver Manager on at least one charge",
            },
        ),
        snapshot(
            tmp_path,
            LATE,
            {"A": "Liquidation", "B": "Liquidation", "E": "Active", "G": "Active", "H": "Active"},
        ),
    ]
    notices = pl.DataFrame(
        [
            notice("A", date(2023, 3, 10), "cvl"),
            notice("A", date(2023, 3, 1), "petition"),  # a petition is never the event
            notice("D", date(2023, 4, 1), "mvl"),
            notice("F", date(2023, 2, 1), "compulsory"),
            notice("G", date(2022, 12, 1), "cvl"),  # before t0: ignored
            notice("E", date(2024, 6, 1), "administration"),  # after follow-up ends: ignored
        ]
    )
    at_risk = pl.DataFrame({"company_number": list(at_t0)})
    result = {
        r["company_number"]: r
        for r in outcomes(at_risk, notices, later, T0, END).iter_rows(named=True)
    }

    assert result["A"]["cause"] == INSOLVENCY and result["A"]["event_date"] == date(2023, 3, 10)
    assert result["A"]["label_source"] == "gazette" and result["A"]["gz_kind"] == "cvl"
    assert result["A"]["time_days"] == 68
    midpoint = date(2023, 4, 1)  # halfway between t0 and the snapshot that first showed it
    assert (result["B"]["cause"], result["B"]["event_date"], result["B"]["label_source"]) == (
        INSOLVENCY,
        midpoint,
        "register",
    )
    assert (result["C"]["cause"], result["C"]["event_date"]) == (DISSOLUTION, midpoint)
    assert (result["D"]["cause"], result["D"]["label_source"]) == (DISSOLUTION, "gazette_mvl")
    assert result["D"]["event_date"] == date(2023, 4, 1)
    assert (result["E"]["cause"], result["E"]["event_date"]) == (CENSORED, END)
    assert (result["F"]["cause"], result["F"]["event_date"]) == (INSOLVENCY, date(2023, 2, 1))
    assert result["G"]["cause"] == CENSORED
    assert result["H"]["cause"] == CENSORED  # a receiver over one asset is not insolvency


def test_status_rules_and_population() -> None:
    statuses = pl.DataFrame(
        {
            "status": [
                "Active",
                "Liquidation",
                "In Administration",
                "VOLUNTARY ARRANGEMENT / RECEIVER MANAGER",
                "Live but Receiver Manager on at least one charge",
            ]
        }
    )
    flags = statuses.select(is_insolvency_status(pl.col("status"))).to_series().to_list()
    assert flags == [False, True, True, True, False]
    snap = pl.LazyFrame(
        {
            "company_number": ["1", "2", "3", "4"],
            "category": [
                "Private Limited Company",
                "Private Limited Company",
                "Limited Liability Partnership",
                "Private Limited Company",
            ],
            "status": ["Active", "Active - Proposal to Strike off", "Active", "Liquidation"],
        }
    )
    assert population(snap).collect()["company_number"].to_list() == ["1", "2"]


# ---------------------------------------------------------------- point-in-time
FILINGS = pl.LazyFrame(
    {
        "company_number": ["X", "X", "X", "Y"],
        "available_from": [
            date(2022, 3, 31),
            date(2023, 3, 31),
            date(2024, 3, 31),
            date(2022, 9, 30),
        ],
        "made_up_date": [
            date(2021, 6, 30),
            date(2022, 6, 30),
            date(2023, 6, 30),
            date(2021, 12, 31),
        ],
        "net_assets": [100.0, -50.0, -900.0, 20.0],
    }
)


def test_pit_latest_never_sees_the_future() -> None:
    at = (
        pit_latest(FILINGS, date(2023, 6, 1), order=("made_up_date",))
        .collect()
        .sort("company_number")
    )
    assert at["net_assets"].to_list() == [-50.0, 20.0]
    # leakage test: rewrite or delete everything after t0, and the features must not move
    tampered = FILINGS.with_columns(
        pl.when(pl.col("available_from") > date(2023, 6, 1))
        .then(pl.lit(1e9))
        .otherwise(pl.col("net_assets"))
        .alias("net_assets")
    )
    again = (
        pit_latest(tampered, date(2023, 6, 1), order=("made_up_date",))
        .collect()
        .sort("company_number")
    )
    assert again.equals(at)
    truncated = FILINGS.filter(pl.col("available_from") <= date(2023, 6, 1))
    assert (
        pit_latest(truncated, date(2023, 6, 1), order=("made_up_date",))
        .collect()
        .sort("company_number")
        .equals(at)
    )


def test_pit_window_counts_only_the_lookback() -> None:
    rows = pit_window(FILINGS, date(2023, 6, 1), days=365).collect()
    assert sorted(rows["available_from"].to_list()) == [date(2022, 9, 30), date(2023, 3, 31)]
