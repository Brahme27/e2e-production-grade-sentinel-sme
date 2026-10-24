"""End-to-end dataset build on a tiny synthetic data lake (with one real filing)."""

from __future__ import annotations

import gzip
import io
import zipfile
from datetime import date
from pathlib import Path

import httpx
import polars as pl
import pytest

from sentinel.config import PROJECT_ROOT, Settings
from sentinel.dataset import build_population, financials, gold, resolved_notices, sample
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.register import snapshot_path
from sentinel.ingest.sources import load_sources
from sentinel.labels.outcomes import DISSOLUTION, INSOLVENCY

T0 = date(2023, 8, 1)  # a real landmark from configs/sources.yaml
FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ixbrl" / "10347801_2017-08-31.html.gz"
ARCHIVE_URL = "https://files.example/Accounts_Monthly_Data-June2023.zip"


def write_snapshot(settings: Settings, day: date, rows: list[dict[str, object]]) -> None:
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    snap = next(s for s in sources.register_snapshots if s.date == day)
    path = snapshot_path(settings, snap)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = {
        "category": "Private Limited Company",
        "postcode": "M1 1AA",
        "incorporation_date": date(2015, 1, 1),
        "accounts_category": "MICRO ENTITY",
        "accounts_next_due": date(2024, 3, 31),
        "accounts_last_made_up": date(2022, 6, 30),
        "conf_stmt_next_due": date(2024, 1, 1),
        "returns_next_due": None,
        "mort_charges": 0,
        "mort_outstanding": 0,
        "mort_satisfied": 0,
        "sic_1": "41100 - Development of building projects",
        "last_name_change": None,
        "accounts_ref_month": 6,
    }
    dates = (
        "incorporation_date",
        "accounts_next_due",
        "accounts_last_made_up",
        "conf_stmt_next_due",
        "returns_next_due",
        "last_name_change",
    )
    # the same types real snapshots get from the converter (all-None columns stay dates)
    pl.DataFrame(
        [base | r for r in rows], schema_overrides=dict.fromkeys(dates, pl.Date)
    ).write_parquet(path)


@pytest.fixture
def lake(tmp_path: Path) -> Settings:
    settings = Settings(data_dir=tmp_path / "data", document_workers=2)
    names = {"INSOLVENT": "Doomed Ltd", "DISSOLVED": "Quiet Ltd", "SURVIVOR": "Steady Ltd"}
    at_t0 = [
        {"company_number": n, "company_name": names[n], "status": "Active"}
        for n in ("INSOLVENT", "DISSOLVED", "SURVIVOR")
    ]
    write_snapshot(settings, date(2022, 10, 12), at_t0)  # the previous snapshot
    write_snapshot(settings, T0, at_t0)
    write_snapshot(
        settings,
        date(2024, 5, 1),
        [
            {"company_number": "INSOLVENT", "company_name": "Doomed Ltd", "status": "Liquidation"},
            {"company_number": "SURVIVOR", "company_name": "Steady Ltd", "status": "Active"},
        ],
    )
    gazette = settings.bronze_dir / "gazette"
    gazette.mkdir(parents=True)
    pl.DataFrame(
        {
            "notice_id": [1, 2],
            "category": ["G405010202", "G405010307"],
            "kind": ["cvl", "petition"],
            "notice_code": ["2443", "2450"],
            "published": [date(2023, 11, 20), date(2023, 6, 1)],
            "company_name": ["DOOMED LIMITED", "Doomed Ltd"],
            "company_number": ["INSOLVENT", None],  # the petition is matched by name
        }
    ).write_parquet(gazette / "notices.parquet")
    macro = settings.bronze_dir / "macro"
    macro.mkdir(parents=True)
    pl.DataFrame(
        {"date": [date(2022, 1, 1), date(2023, 6, 22)], "bank_rate": [0.25, 5.0]}
    ).write_parquet(macro / "bank_rate.parquet")
    document = gzip.decompress(FIXTURE.read_bytes())
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("Prod224_1_INSOLVENT_20170831.html", document)
    settings.raw_dir.mkdir(parents=True)
    (settings.raw_dir / "archive.zip").write_bytes(buffer.getvalue())
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as archive:
        info = archive.infolist()[0]
    index = settings.bronze_dir / "accounts_index"
    index.mkdir(parents=True)
    pl.DataFrame(
        {
            "company_number": ["INSOLVENT"],
            "made_up_date": [date(2017, 8, 31)],
            "filed_month": [date(2023, 6, 1)],
            "format": ["html"],
            "member": [info.filename],
            "offset": [info.header_offset],
            "compressed_size": [info.compress_size],
            "size": [info.file_size],
            "method": [info.compress_type],
            "archive_url": [ARCHIVE_URL],
        }
    ).write_parquet(index / "month=2023-06.parquet")
    return settings


def serve_archive(settings: Settings) -> PoliteClient:
    body = (settings.raw_dir / "archive.zip").read_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        start, end = request.headers["range"].removeprefix("bytes=").split("-")
        return httpx.Response(206, content=body[int(start) : int(end) + 1])

    return PoliteClient(
        settings.raw_dir / "cache", "test", delay_seconds=0, transport=httpx.MockTransport(handler)
    )


def test_population_sample_financials_gold(lake: Settings) -> None:
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    population_path = build_population(lake, sources, T0)
    pop = {
        r["company_number"]: r
        for r in pl.read_parquet(population_path / "part-*.parquet").iter_rows(named=True)
    }
    assert pop["INSOLVENT"]["cause"] == INSOLVENCY and pop["INSOLVENT"]["label_source"] == "gazette"
    assert pop["INSOLVENT"]["petitions_ever"] == 1  # matched by name, published before t0
    assert pop["DISSOLVED"]["cause"] == DISSOLUTION
    assert pop["SURVIVOR"]["cause"] == 0 and pop["SURVIVOR"]["bank_rate"] == 5.0
    assert (
        pop["INSOLVENT"]["has_electronic_accounts"]
        and not pop["SURVIVOR"]["has_electronic_accounts"]
    )
    assert build_population(lake, sources, T0) == population_path  # cached
    matching = resolved_notices(lake, sources)
    assert matching.filter(pl.col("kind") == "petition")["match"].to_list() == ["name"]

    drawn = sample(
        lake, [T0], {"seed": 3, "case_horizon_days": 730, "case_rate": 1.0, "control_rate": 1.0}
    )
    assert drawn.height == 3

    client = serve_archive(lake)
    parsed = financials(lake, sources, client)
    assert parsed.filter(pl.col("parse_ok")).height == 1
    assert financials(lake, sources, client).height == 1  # resumable: nothing fetched twice

    observations = pl.read_parquet(gold(lake))
    insolvent = observations.filter(pl.col("company_number") == "INSOLVENT").row(0, named=True)
    assert insolvent["has_financials"] and insolvent["current_assets"] == 83514.0
    assert insolvent["y_12m"] and insolvent["split"] == "valid"
    assert insolvent["current_ratio"] == pytest.approx(83514 / 84897)
    survivor = observations.filter(pl.col("company_number") == "SURVIVOR").row(0, named=True)
    assert not survivor["has_financials"] and not survivor["y_12m"]


def test_provisional_build_without_gazette(lake: Settings) -> None:
    (lake.bronze_dir / "gazette" / "notices.parquet").unlink()
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    pop = pl.read_parquet(build_population(lake, sources, T0) / "part-*.parquet")
    insolvent = pop.filter(pl.col("company_number") == "INSOLVENT").row(0, named=True)
    assert insolvent["cause"] == INSOLVENCY and insolvent["label_source"] == "register"
