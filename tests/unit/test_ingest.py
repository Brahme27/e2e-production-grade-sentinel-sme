"""Ingestion: polite HTTP, remote ZIP reading, register snapshots, Gazette, accounts index."""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import httpx
import polars as pl
import pytest

from sentinel.config import PROJECT_ROOT, Settings
from sentinel.ingest import accounts_index, gazette, register
from sentinel.ingest.http import FetchError, PoliteClient
from sentinel.ingest.remote_zip import Member, decode_member, list_members, read_member
from sentinel.ingest.sources import load_sources


# ---------------------------------------------------------------- helpers
def ranged(body: bytes, request: httpx.Request) -> httpx.Response:
    """Serve ``body`` honouring a Range header, like a real file server."""
    if request.method == "HEAD":
        return httpx.Response(200, headers={"content-length": str(len(body))})
    spec = request.headers.get("range")
    if not spec:
        return httpx.Response(200, content=body)
    start_s, end_s = spec.removeprefix("bytes=").split("-")
    start = int(start_s)
    if start >= len(body):
        return httpx.Response(416)
    end = min(int(end_s) if end_s else len(body) - 1, len(body) - 1)
    return httpx.Response(206, content=body[start : end + 1])


def client_for(tmp_path: Path, handler: object, sleeps: list[float] | None = None) -> PoliteClient:
    record = sleeps if sleeps is not None else []
    return PoliteClient(
        tmp_path / "cache",
        "Sentinel-test",
        delay_seconds=0.0,
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
        sleep=record.append,
    )


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


# ---------------------------------------------------------------- http
def test_crawl_delay_from_robots_is_honoured(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 10\nDisallow: /private")
        return httpx.Response(200, content=b"ok")

    sleeps: list[float] = []
    client = client_for(tmp_path, handler, sleeps)
    assert client.delay_for("https://gazette.example/a") == 10.0
    client.get("https://gazette.example/a")
    client.get("https://gazette.example/b")
    assert sleeps and sleeps[-1] > 9  # waited before the second request
    assert client.get("https://gazette.example/a").from_cache
    with pytest.raises(FetchError, match="robots"):
        client.get("https://gazette.example/private/x")
    # a reboot can leave an empty cache entry: it must be fetched again, not served
    client._cache_path("https://gazette.example/a").write_bytes(b"")
    again = client.get("https://gazette.example/a")
    assert not again.from_cache and again.content == b"ok"
    assert client._cache_path("https://gazette.example/a").read_bytes() == b"ok"


def test_host_delay_override_and_retries(tmp_path: Path) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls.append(request.url.path)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, content=b"x")

    client = client_for(tmp_path, handler)
    client.host_delays = {"files.example": 0.0}
    assert client.get("https://files.example/f").content == b"x"
    assert len(calls) == 3
    gone = client_for(tmp_path / "2", lambda r: httpx.Response(404))
    with pytest.raises(FetchError, match="404"):
        gone.get("https://files.example/missing")


def test_download_resumes_from_partial_file(tmp_path: Path) -> None:
    body = bytes(range(256)) * 50
    seen_ranges: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        seen_ranges.append(request.headers.get("range"))
        return ranged(body, request)

    dest = tmp_path / "big.zip"
    (tmp_path / "big.zip.part").write_bytes(body[:1000])  # an interrupted earlier attempt
    client_for(tmp_path, handler).download("https://files.example/big.zip", dest)
    assert dest.read_bytes() == body
    assert seen_ranges == ["bytes=1000-"]


def test_read_range_requires_server_support(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=b"whole file")

    with pytest.raises(FetchError, match="Range"):
        client_for(tmp_path, handler).read_range("https://files.example/f", 0, 3)


# ---------------------------------------------------------------- remote zip
def test_remote_zip_lists_and_reads_members(tmp_path: Path) -> None:
    files = {
        "Prod224_1666_00000452_20230430.html": b"<html>" + b"a" * 5000 + b"</html>",
        "Prod224_1666_SC123456_20221231.xml": b"<xbrl>accounts</xbrl>",
    }
    body = zip_bytes(files)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404) if request.url.path == "/robots.txt" else ranged(body, request)

    client = client_for(tmp_path, handler)
    url = "https://files.example/Accounts.zip"
    members = list_members(client, url)
    assert [m.name for m in members] == list(files)
    for member in members:
        assert read_member(client, url, member) == files[member.name]
    with pytest.raises(ValueError, match="local header"):
        decode_member(b"\x00" * 64, members[0])


# ---------------------------------------------------------------- sources
def test_real_sources_config() -> None:
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    assert len(sources.landmarks) == 6 and sources.landmarks[0] == date(2021, 10, 1)
    assert sources.register_snapshots[0].date == date(2020, 5, 1)  # still dates exits
    latest = sources.register_snapshots[-1]
    assert sources.snapshot_url(latest).startswith("https://download.companieshouse.gov.uk/")
    assert "web.archive.org" in sources.snapshot_url(sources.register_snapshots[0])
    assert sources.accounts_url(date(2024, 1, 1)).endswith(
        "/archive/Accounts_Monthly_Data-January2024.zip"
    )
    assert sources.accounts_url(date(2025, 2, 1)).endswith(
        ".uk/Accounts_Monthly_Data-February2025.zip"
    )
    months = sources.accounts_months.months()
    assert months[0] == date(2018, 5, 1) and months[-1] == date(2026, 9, 1)
    assert "G305010400" not in sources.gazette.categories  # solvent liquidations excluded


# ---------------------------------------------------------------- register snapshots
CSV = (
    "CompanyName, CompanyNumber,RegAddress.PostCode,CompanyCategory,CompanyStatus,"
    "IncorporationDate,Accounts.NextDueDate,Accounts.LastMadeUpDate,Accounts.AccountCategory,"
    "Mortgages.NumMortCharges,SICCode.SicText_1\n"
    "ACME LTD,123456,AB1 2CD,Private Limited Company,Active,01/02/2015,30/09/2024,"
    "31/12/2022,MICRO ENTITY,2,41100 - Development of building projects\n"
    "BETA LTD,sc000001,EH1 1AA,Private Limited Company,Liquidation,15/06/2010,,,FULL,,\n"
)


def test_register_snapshot_conversion(tmp_path: Path) -> None:
    zip_path = tmp_path / "snap.zip"
    zip_path.write_bytes(zip_bytes({"BasicCompanyData-2024-05-01.csv": CSV.encode()}))
    out = tmp_path / "snapshot=2024-05-01.parquet"
    assert register.convert(zip_path, out, keep_names=False) == 2
    frame = pl.read_parquet(out)
    assert "company_name" not in frame.columns  # names only kept for the latest snapshot
    acme = frame.row(0, named=True)
    assert acme["company_number"] == "123456"
    assert acme["accounts_next_due"] == date(2024, 9, 30)
    assert acme["mort_charges"] == 2
    assert acme["conf_stmt_next_due"] is None  # column absent in this file → typed null
    assert frame.row(1, named=True)["company_number"] == "SC000001"
    assert not list(tmp_path.glob(".*.csv"))  # the temporary CSV is cleaned up


# ---------------------------------------------------------------- gazette
def test_gazette_parsing_and_windows() -> None:
    assert gazette.normalise_number("SC 12345") == "SC012345"
    assert gazette.normalise_number("1234567") == "01234567"
    windows = gazette.month_windows(date(2023, 1, 15), date(2023, 3, 10))
    assert windows == [
        (date(2023, 1, 15), date(2023, 1, 31)),
        (date(2023, 2, 1), date(2023, 2, 28)),
        (date(2023, 3, 1), date(2023, 3, 10)),
    ]
    entry = {
        "id": "https://www.thegazette.co.uk/id/notice/4294092",
        "f:notice-code": "2443",
        "published": "2023-03-01T10:00:00",
        "title": "FAMO LTD",
        "content": "<div><p>Company Number: 13270018 Name of Company: FAMO LTD</p></div>",
    }
    row = gazette.parse_entry(entry, "G405010202", "cvl")
    assert row["company_number"] == "13270018" and row["notice_id"] == 4294092
    assert row["published"] == date(2023, 3, 1)
    no_number = gazette.parse_entry(
        {**entry, "content": "<p>Petition presented</p>"}, "x", "petition"
    )
    assert no_number["company_number"] is None


def test_gazette_harvest_pages_through_results(tmp_path: Path) -> None:
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    config = sources.gazette.model_copy(
        update={
            "start": date(2023, 3, 1),
            "end": date(2023, 3, 31),
            "page_size": 2,
            "categories": {"G405010202": sources.gazette.categories["G405010202"]},
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        page = int(request.url.params["results-page"])
        entries = [
            {
                "id": f"https://x/notice/{page * 10 + i}",
                "published": "2023-03-02T09:00:00",
                "title": f"CO {page}{i}",
                "content": f"Company Number: 1{page}{i}00000",
            }
            for i in range(2 if page < 2 else 1)
        ]
        return httpx.Response(200, json={"f:total": "3", "entry": entries})

    rows = gazette.harvest(client_for(tmp_path, handler), config)
    assert len(rows) == 3 and {r["kind"] for r in rows} == {"cvl"}


def test_gazette_harvest_splits_a_window_around_an_empty_page(tmp_path: Path) -> None:
    sources = load_sources(PROJECT_ROOT / "configs" / "sources.yaml")
    config = sources.gazette.model_copy(
        update={
            "start": date(2026, 3, 1),
            "end": date(2026, 3, 31),
            "page_size": 1,
            "categories": {"G405010402": sources.gazette.categories["G405010402"]},
        }
    )
    notices = {date(2026, 3, 5): 1, date(2026, 3, 20): 2}  # day published -> notice id

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        first = date.fromisoformat(request.url.params["start-publish-date"])
        last = date.fromisoformat(request.url.params["end-publish-date"])
        page = int(request.url.params["results-page"])
        if (first, last, page) == (date(2026, 3, 1), date(2026, 3, 31), 2):
            return httpx.Response(200, content=b"")  # what CloudFront served for real
        inside = sorted((d, i) for d, i in notices.items() if first <= d <= last)
        entry = [
            {
                "id": f"https://x/notice/{i}",
                "published": f"{d.isoformat()}T09:00:00",
                "title": "CO",
                "content": f"Company Number: 0000000{i}",
            }
            for d, i in inside[page - 1 : page]
        ]
        return httpx.Response(200, json={"f:total": str(len(inside)), "entry": entry})

    rows = gazette.harvest(client_for(tmp_path, handler), config)
    assert sorted(r["notice_id"] for r in rows) == [1, 2]  # no loss, no double count
    assert gazette.split_window((date(2026, 3, 1), date(2026, 3, 31))) == [
        (date(2026, 3, 1), date(2026, 3, 16)),
        (date(2026, 3, 17), date(2026, 3, 31)),
    ]
    assert gazette.split_window((date(2026, 3, 1), date(2026, 3, 1))) == []


# ---------------------------------------------------------------- accounts index
def test_accounts_index_parses_filenames(tmp_path: Path) -> None:
    month = date(2024, 1, 1)
    frame = accounts_index.parse_members(
        month,
        "https://files.example/a.zip",
        [
            ("Prod224_1666_00000452_20230430.html", 0, 10, 20, 8),
            ("Prod224_1666_SC123456_20221231.xml", 50, 10, 20, 8),
            ("readme.txt", 90, 1, 1, 0),
        ],
    )
    assert frame["company_number"].to_list() == ["00000452", "SC123456"]
    assert frame["made_up_date"].to_list() == [date(2023, 4, 30), date(2022, 12, 31)]
    assert frame["format"].to_list() == ["html", "xml"]
    settings = Settings(data_dir=tmp_path)
    assert accounts_index.index_path(settings, month).name == "month=2024-01.parquet"


def test_member_record_is_hashable() -> None:
    assert len({Member("a", 0, 1, 1, 8), Member("a", 0, 1, 1, 8)}) == 1
