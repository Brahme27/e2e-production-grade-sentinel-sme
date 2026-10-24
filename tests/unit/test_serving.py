"""Serving end to end: store build → live scoring → API (score, memo, portfolios, model card)."""

from __future__ import annotations

import gzip
import io
import json
import zipfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import polars as pl
import pytest
from fastapi.testclient import TestClient

from sentinel.api.app import create_app
from sentinel.config import PROJECT_ROOT, Settings
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.sources import load_sources
from sentinel.llm.client import LLMClient, LLMResponse
from sentinel.memo import evaluate as memo_evaluate
from sentinel.models import train
from sentinel.serving import store
from sentinel.serving.scorer import Scorer, UnknownCompanyError, fact_sheet
from tests.unit.test_train import synthetic_gold

FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ixbrl" / "10347801_2017-08-31.html.gz"
DATES = (
    "incorporation_date",
    "accounts_next_due",
    "accounts_last_made_up",
    "conf_stmt_next_due",
    "returns_next_due",
    "last_name_change",
    "dissolution_date",
)
KEY = {"X-API-Key": "k"}


def write_snapshot(folder: Path, day: date, rows: list[dict[str, Any]]) -> None:
    base = {
        "company_name": "X LTD",
        "category": "Private Limited Company",
        "postcode": "M1 1AA",
        "country_of_origin": "United Kingdom",
        "incorporation_date": date(2015, 1, 1),
        "dissolution_date": None,
        "accounts_ref_day": 31,
        "accounts_ref_month": 8,
        "accounts_category": "MICRO ENTITY",
        "accounts_next_due": date(2026, 5, 31),
        "accounts_last_made_up": date(2025, 8, 31),
        "returns_next_due": None,
        "returns_last_made_up": None,
        "conf_stmt_next_due": date(2026, 12, 1),
        "conf_stmt_last_made_up": date(2025, 12, 1),
        "mort_charges": 1,
        "mort_outstanding": 1,
        "mort_part_satisfied": 0,
        "mort_satisfied": 0,
        "sic_1": "41100 - Development of building projects",
        "sic_2": None,
        "last_name_change": None,
    }
    pl.DataFrame(
        [base | r for r in rows], schema_overrides=dict.fromkeys(DATES, pl.Date)
    ).write_parquet(folder / f"snapshot={day}.parquet")


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    root = tmp_path_factory.mktemp("serving")
    settings = Settings(
        reports_dir=root / "reports",
        data_dir=root / "data",
        artifacts_dir=root / "art",
        database_url=f"sqlite:///{(root / 'db.sqlite').as_posix()}",
        api_key="k",
    )
    register = settings.bronze_dir / "register"
    register.mkdir(parents=True)
    companies = [
        {"company_number": "00000101", "company_name": "DOOMED WIDGETS LTD", "status": "Active"},
        {
            "company_number": "00000202",
            "company_name": "STEADY WIDGETS LTD",
            "status": "Active",
            "accounts_next_due": date(2026, 1, 31),
        },
    ]
    write_snapshot(register, date(2026, 7, 1), companies)
    write_snapshot(register, date(2026, 10, 1), companies)
    document = gzip.decompress(FIXTURE.read_bytes())
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("Prod224_1_00000101_20170831.html", document)
    archive_bytes = buffer.getvalue()
    info = zipfile.ZipFile(io.BytesIO(archive_bytes)).infolist()[0]
    index = settings.bronze_dir / "accounts_index"
    index.mkdir(parents=True)
    pl.DataFrame(
        {
            "company_number": ["00000101", "00000202"],
            "made_up_date": [date(2017, 8, 31), date(2024, 8, 31)],
            "filed_month": [date(2026, 2, 1), date(2025, 9, 1)],
            "format": ["html", "html"],
            "member": [info.filename, "missing.html"],
            "offset": [info.header_offset, 0],
            "compressed_size": [info.compress_size, 1],
            "size": [info.file_size, 1],
            "method": [info.compress_type, 8],
            "archive_url": ["x", "x"],
        }
    ).write_parquet(index / "month=2026-02.parquet")
    (settings.bronze_dir / "gazette").mkdir(parents=True)
    pl.DataFrame(
        {
            "company_number": ["00000101"],
            "company_name": ["DOOMED WIDGETS LTD"],
            "published": [date(2026, 8, 1)],
            "kind": ["petition"],
        }
    ).write_parquet(settings.bronze_dir / "gazette" / "notices.parquet")
    (settings.bronze_dir / "macro").mkdir(parents=True)
    pl.DataFrame({"date": [date(2024, 8, 1)], "bank_rate": [5.0]}).write_parquet(
        settings.bronze_dir / "macro" / "bank_rate.parquet"
    )
    store.build(settings)
    store.build(settings)  # a refresh keeps the store it replaced, for rollback
    assert (store.serving_dir(settings) / f"{store.DB_NAME}.prev").exists()

    settings.gold_dir.mkdir(parents=True)
    synthetic_gold(800).write_parquet(settings.gold_dir / "observations.parquet")
    original_rows = train.BOOSTED_SURVIVAL_ROWS
    train.BOOSTED_SURVIVAL_ROWS = 500
    try:
        train.run(settings, trials=1, skip=("M2_ebm", "ablations"))
    finally:
        train.BOOSTED_SURVIVAL_ROWS = original_rows

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        start, end = request.headers["range"].removeprefix("bytes=").split("-")
        if "February2026" not in str(request.url):
            return httpx.Response(404)
        return httpx.Response(206, content=archive_bytes[int(start) : int(end) + 1])

    client = PoliteClient(
        root / "cache", "test", delay_seconds=0, transport=httpx.MockTransport(handler)
    )
    import joblib  # noqa: PLC0415

    scorer = Scorer(
        store=store.ServingStore(settings.serving_db),
        bundle=joblib.load(settings.artifacts_dir / "model" / "bundle.joblib"),
        sources=load_sources(PROJECT_ROOT / "configs" / "sources.yaml"),
        client=client,
        cache_dir=root / "docs",
    )
    yield {"settings": settings, "scorer": scorer, "root": root}
    scorer.store.close()


def test_store_lookups(world: dict[str, Any]) -> None:
    store_ = world["scorer"].store
    assert store_.as_of == date(2026, 10, 1)
    current, previous = store_.register("00000101")
    assert current["company_name"][0] == "DOOMED WIDGETS LTD" and previous.height == 1
    assert store_.accounts_index("00000101").height == 1
    assert [r["company_number"] for r in store_.search("widgets")] == ["00000101", "00000202"]
    assert store_.search("x") == []  # too short
    assert sorted(store_.sample_active(5, seed=1)) == ["00000101", "00000202"]


def test_live_scoring_with_a_real_filing(world: dict[str, Any]) -> None:
    result = world["scorer"].score("00000101")
    assert 0.0 <= result["pd_12m"] <= 1.0
    assert result["band"] in {"low", "watch", "high", "critical"}
    assert set(result["cumulative_incidence"]) == {"6m", "12m", "18m", "24m"}
    assert result["has_financials"] and result["figures"]["current_assets"] == 83514.0
    assert result["petitions_12m"] == 1 and result["filing_timeline"][0]["made_up"] == "2017-08-31"
    assert (world["root"] / "docs" / "Prod224_1_00000101_20170831.html.json").exists()  # cached
    other = world["scorer"].score("00000202")  # its document cannot be fetched: still scored
    assert not other["has_financials"]
    with pytest.raises(UnknownCompanyError):
        world["scorer"].score("99999999")
    sheet = fact_sheet(result)
    assert (
        sheet["risk"]["pd_12m"] == result["pd_12m"]
        and sheet["company"]["name"] == "DOOMED WIDGETS LTD"
    )


class MemoLLM:
    def __call__(
        self, alias: str, messages: list[dict[str, str]], *, json_mode: bool, max_tokens: int
    ) -> LLMResponse:
        sheet = json.loads(
            messages[-1]["content"].split("Fact sheet:\n", 1)[1].split("\n\nYour previous", 1)[0]
        )
        pd12 = sheet["risk"]["pd_12m"] * 100
        reply = {
            "summary": f"The model estimates a 12-month insolvency probability of {pd12:.1f}% for this company.",
            "key_risks": ["A winding-up petition was filed in the last 12 months."],
            "mitigants": [],
            "recommended_action": "refer",
            "review_date": "2027-01-01",
            "figures_cited": [f"{pd12:.1f}%"],
        }
        return LLMResponse(json.dumps(reply), model="fake")


def test_memo_evaluation(world: dict[str, Any], tmp_path: Path) -> None:
    settings: Settings = world["settings"]
    report = memo_evaluate.run(
        settings, 5, seed=1, scorer=world["scorer"], llm=LLMClient(MemoLLM(), tmp_path / "llm")
    )
    assert report["memos"] == report["written"] == 2
    assert report["verified_first_draft"] == 2 and report["flagged"] == 0
    assert report["numeric_faithfulness"] == 1.0
    assert (settings.reports_dir / "memo_eval.json").exists()
    offline = memo_evaluate.run(
        settings, 5, seed=1, scorer=world["scorer"], llm=LLMClient(None, tmp_path / "llm2")
    )
    assert offline["unavailable"] == 2 and offline["numeric_faithfulness"] is None


def test_api_end_to_end(world: dict[str, Any], tmp_path: Path) -> None:
    settings: Settings = world["settings"]
    app = create_app(settings, scorer=world["scorer"], llm=LLMClient(MemoLLM(), tmp_path / "llm"))
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        assert c.get("/ready").json()["data_as_of"] == "2026-10-01"
        assert c.get("/v1/companies/00000101/score").status_code == 401
        scored = c.get("/v1/companies/101/score", headers=KEY).json()  # padded to 00000101
        assert scored["company_number"] == "00000101"
        assert c.get("/v1/companies/00000101/explain", headers=KEY).json()["band"] == scored["band"]
        assert c.get("/v1/companies/99999999/score", headers=KEY).status_code == 404
        assert c.get("/v1/companies/bad!/score", headers=KEY).status_code == 422
        assert (
            c.get("/v1/companies/search?q=steady", headers=KEY).json()[0]["company_number"]
            == "00000202"
        )
        memo = c.post("/v1/companies/00000101/memo", headers=KEY).json()
        assert memo["status"] == "verified" and memo["verification"]["unverified"] == []
        created = c.post(
            "/v1/portfolios",
            json={
                "name": "Top customers",
                "company_numbers": ["00000101", "202", "99999999"],
                "exposures": {"101": 40000},
            },
            headers=KEY,
        )
        assert created.status_code == 202
        portfolio_id = created.json()["id"]
        view = c.get(f"/v1/portfolios/{portfolio_id}", headers=KEY).json()
        assert view["latest_run"]["status"] == "done" and view["latest_run"]["failed"] == 1
        assert view["scores"][-1]["error"] == "not on the register"
        doomed = next(r for r in view["scores"] if r["company_number"] == "00000101")
        assert (
            doomed["exposure"] == 40000
            and doomed["expected_loss"] == doomed["pd_12m"] * 40000 * 0.7
        )
        assert view["expected_loss_12m"] == doomed["expected_loss"]
        assert [p["id"] for p in c.get("/v1/portfolios", headers=KEY).json()] == [portfolio_id]
        assert c.post(f"/v1/portfolios/{portfolio_id}/runs", headers=KEY).status_code == 202
        moves = c.get(f"/v1/portfolios/{portfolio_id}/migrations", headers=KEY).json()
        assert moves["runs_compared"] == 2 and moves["alerts"] == []
        assert c.get("/v1/portfolios/nope", headers=KEY).status_code == 404
        report = c.get("/v1/model/report", headers=KEY).json()
        assert report["champion"] and "models" in report
        card = c.get("/v1/model/card", headers=KEY).json()
        assert card["name"] == "sentinel-pd-12m" and card["data_as_of"] == "2026-10-01"
        assert "sentinel_scores_total" in c.get("/metrics").text


def test_api_without_a_model_is_not_ready(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "d",
        artifacts_dir=tmp_path / "a",
        database_url=f"sqlite:///{(tmp_path / 'x.db').as_posix()}",
    )
    with TestClient(create_app(settings, llm=LLMClient(None, tmp_path / "llm"))) as c:
        assert c.get("/ready").status_code == 503
        assert c.get("/v1/companies/00000101/score").status_code == 503
