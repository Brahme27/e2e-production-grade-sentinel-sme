"""Sentinel-SME endpoints: score, explain, memo, portfolios, model card."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from prometheus_client import Counter, Histogram
from pydantic import BaseModel, Field

from sentinel import portfolio
from sentinel.api.limits import limit_memos
from sentinel.memo.generate import generate_memo
from sentinel.serving.scorer import Scorer, UnknownCompanyError, fact_sheet

SCORES = Counter("sentinel_scores_total", "Companies scored", ["band"])
SCORE_LATENCY = Histogram(
    "sentinel_score_seconds",
    "Live scoring latency (incl. any document fetch)",
    buckets=(0.05, 0.1, 0.15, 0.25, 0.5, 1, 2, 5),
)
MEMOS = Counter("sentinel_memos_total", "Memos generated", ["status"])
COMPANY_NUMBER = re.compile(r"^[A-Z0-9]{8}$")
CACHE_SECONDS = 600

router = APIRouter(prefix="/v1", tags=["sentinel"])


def scorer(request: Request) -> Scorer:
    found: Scorer | None = getattr(request.app.state, "scorer", None)
    if found is None:
        raise HTTPException(status_code=503, detail="model or serving store not loaded")
    return found


def _number(raw: str) -> str:
    number = raw.strip().upper()
    if number.isdigit() and len(number) < 8:  # noqa: PLR2004
        number = number.zfill(8)
    if not COMPANY_NUMBER.match(number):
        raise HTTPException(
            status_code=422,
            detail="a company number is 8 letters/digits, e.g. 01234567 or SC123456",
        )
    return number


def score_or_404(
    request: Request, engine: Scorer, number: str, *, fresh: bool = False
) -> dict[str, Any]:
    """For HTTP callers: an unknown company is a 404."""
    try:
        return score_cached(request, engine, number, fresh=fresh)
    except UnknownCompanyError as exc:
        raise HTTPException(
            status_code=404, detail=f"{number} is not on the register snapshot"
        ) from exc


def score_cached(
    request: Request, engine: Scorer, number: str, *, fresh: bool = False
) -> dict[str, Any]:
    """Score with a short in-process cache; UnknownCompanyError propagates to the caller."""
    cache: dict[str, tuple[float, dict[str, Any]]] = request.app.state.score_cache
    hit = None if fresh else cache.get(number)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    started = time.perf_counter()
    result = engine.score(number)
    SCORE_LATENCY.observe(time.perf_counter() - started)
    SCORES.labels(result["band"]).inc()
    cache[number] = (time.monotonic(), result)
    return result


@router.get("/companies/search")
def search(
    q: Annotated[str, Query(min_length=2, max_length=80)],
    engine: Annotated[Scorer, Depends(scorer)],
) -> list[dict[str, Any]]:
    """Find companies by name (or exact number)."""
    return engine.store.search(q)


@router.get("/companies/{number}/score")
def score(
    number: str,
    request: Request,
    engine: Annotated[Scorer, Depends(scorer)],
    fresh: bool = False,
) -> dict[str, Any]:
    """12-month PD, risk band, insolvency incidence curve, reasons and filing history.

    ``fresh=true`` recomputes instead of using the 10-minute in-process cache (the accounts
    document stays cached on disk).
    """
    return score_or_404(request, engine, _number(number), fresh=fresh)


@router.get("/companies/{number}/explain")
def explain(
    number: str, request: Request, engine: Annotated[Scorer, Depends(scorer)]
) -> dict[str, Any]:
    result = score_or_404(request, engine, _number(number))
    return {
        k: result[k] for k in ("company_number", "pd_12m", "band", "drivers", "mitigants", "model")
    }


@router.post("/companies/{number}/memo", dependencies=[Depends(limit_memos)])
def memo(
    number: str, request: Request, engine: Annotated[Scorer, Depends(scorer)]
) -> dict[str, Any]:
    """A credit memo written by an LLM; every number in it is checked against the facts."""
    sheet = fact_sheet(score_or_404(request, engine, _number(number)))
    result = generate_memo(request.app.state.llm, sheet)
    MEMOS.labels(result.status).inc()
    return {
        "status": result.status,
        "attempts": result.attempts,
        "memo": result.memo.model_dump(mode="json") if result.memo else None,
        "verification": (
            {
                "numbers": result.verification.numbers,
                "verified": result.verification.verified,
                "unverified": result.verification.unverified,
                "flagged_sentences": result.verification.flagged_sentences,
            }
            if result.verification
            else None
        ),
        "fact_sheet": sheet,
        "error": result.error,
    }


class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    company_numbers: list[str] = Field(min_length=1, max_length=portfolio.MAX_COMPANIES)
    exposures: dict[str, float] = Field(
        default_factory=dict, description="optional £ exposure per company number"
    )


def _run(request: Request, portfolio_id: str, tasks: BackgroundTasks) -> str:
    engine = request.app.state.db
    run_id = portfolio.start_run(engine, portfolio_id)
    scorer_ = scorer(request)
    tasks.add_task(
        portfolio.execute_run, engine, run_id, lambda n: score_cached(request, scorer_, n)
    )
    return run_id


@router.post("/portfolios", status_code=202)
def create_portfolio(body: PortfolioIn, request: Request, tasks: BackgroundTasks) -> dict[str, str]:
    """Create a watchlist and score it in the background."""
    numbers = [_number(n) for n in body.company_numbers]
    exposures = {_number(k): max(v, 0.0) for k, v in body.exposures.items()}
    portfolio_id = portfolio.create_portfolio(request.app.state.db, body.name, numbers, exposures)
    return {"id": portfolio_id, "run_id": _run(request, portfolio_id, tasks)}


@router.post("/portfolios/{portfolio_id}/runs", status_code=202)
def rescore(portfolio_id: str, request: Request, tasks: BackgroundTasks) -> dict[str, str]:
    try:
        return {"run_id": _run(request, portfolio_id, tasks)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="unknown portfolio") from exc


@router.get("/portfolios")
def list_portfolios(request: Request) -> list[dict[str, Any]]:
    return portfolio.list_portfolios(request.app.state.db)


@router.get("/portfolios/{portfolio_id}")
def get_portfolio(portfolio_id: str, request: Request) -> dict[str, Any]:
    try:
        return portfolio.view(request.app.state.db, portfolio_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="unknown portfolio") from exc


@router.get("/portfolios/{portfolio_id}/migrations")
def get_migrations(portfolio_id: str, request: Request) -> dict[str, Any]:
    return portfolio.migrations(request.app.state.db, portfolio_id)


@router.get("/model/report")
def model_report(request: Request) -> dict[str, Any]:
    """Everything the Model page shows: comparison, ablations, survival, drift, backtest."""
    reports: Path = request.app.state.settings.reports_dir
    path = reports / "model_comparison.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="no training report yet: run `poe train`")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for name in ("drift", "backtest"):
        extra = reports / "monitoring" / f"{name}.json"
        if extra.exists():
            report[name] = json.loads(extra.read_text(encoding="utf-8"))
    return report


@router.get("/model/card")
def model_card(request: Request) -> dict[str, Any]:
    """Headline validation numbers and intended use (full card: docs/model-card.md)."""
    path = request.app.state.settings.reports_dir / "model_comparison.json"
    report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    champion = report.get("champion")
    engine: Scorer | None = getattr(request.app.state, "scorer", None)
    return {
        "name": "sentinel-pd-12m",
        "champion": champion,
        "test": report.get("models", {}).get(champion, {}).get("test"),
        "conformal": {k: v for k, v in report.get("conformal", {}).items() if k != "by_sector"},
        "data_as_of": engine.store.as_of.isoformat() if engine else None,
        "intended_use": "Early warning for UK private limited companies; supports, never replaces, a credit analyst.",
        "out_of_scope": [
            "consumer credit",
            "large corporates",
            "sole basis for a lending decision",
        ],
    }
