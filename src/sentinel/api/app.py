"""FastAPI app factory: health, readiness, metrics, API key, and the Sentinel endpoints.

At start-up it loads the model bundle and opens the serving store. If either is missing
(e.g. before the first training run) the API still starts, but ``/ready`` reports not ready
and scoring endpoints return 503, so an orchestrator will not send traffic to it.
"""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

import joblib
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from sentinel import __version__
from sentinel.api.limits import SlidingWindowLimiter, limit_requests
from sentinel.api.routes import router
from sentinel.config import Settings, get_settings
from sentinel.ingest.accounts_index import CH_HOST
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.sources import load_sources
from sentinel.llm.client import LLMClient, build_client
from sentinel.log import configure_logging, get_logger
from sentinel.models.features import BUNDLE_VERSION
from sentinel.portfolio import make_engine
from sentinel.serving.scorer import Scorer
from sentinel.serving.store import ServingStore

log = get_logger(__name__)


def require_api_key(request: Request, x_api_key: Annotated[str | None, Header()] = None) -> None:
    expected = request.app.state.settings.api_key
    if expected is None:
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected.get_secret_value()):
        raise HTTPException(status_code=401, detail="invalid or missing API key")


ops = APIRouter(tags=["ops"])


@ops.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@ops.get("/ready", response_model=None)
def ready(request: Request) -> dict[str, Any] | JSONResponse:
    engine: Scorer | None = getattr(request.app.state, "scorer", None)
    if engine is None:
        return JSONResponse(
            {"status": "not ready", "reason": "model or serving store missing"}, status_code=503
        )
    return {
        "status": "ready",
        "version": __version__,
        "model": engine.bundle["champion"],
        "data_as_of": engine.store.as_of.isoformat(),
    }


@ops.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def load_scorer(settings: Settings) -> Scorer | None:
    bundle_path = settings.artifacts_dir / "model" / "bundle.joblib"
    if not (bundle_path.exists() and settings.serving_db.exists()):
        log.warning("scorer_unavailable", bundle=str(bundle_path), store=str(settings.serving_db))
        return None
    bundle = joblib.load(bundle_path)
    if bundle.get("version") != BUNDLE_VERSION:  # built for older feature code: retrain
        log.error("bundle_incompatible", found=bundle.get("version"), expected=BUNDLE_VERSION)
        return None
    sources = load_sources(settings.configs_dir / "sources.yaml")
    return Scorer(
        store=ServingStore(settings.serving_db),
        bundle=bundle,
        sources=sources,
        client=PoliteClient(
            settings.raw_dir / ".http-cache", sources.user_agent, host_delays={CH_HOST: 0.0}
        ),
        cache_dir=settings.data_dir / "serving" / "documents",
    )


def create_app(
    settings: Settings | None = None, *, scorer: Scorer | None = None, llm: LLMClient | None = None
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_json)
        app.state.settings = settings
        app.state.scorer = scorer if scorer is not None else load_scorer(settings)
        app.state.llm = llm or build_client(settings)
        app.state.db = make_engine(settings.database_url)
        app.state.score_cache = {}
        app.state.limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
        app.state.memo_limiter = SlidingWindowLimiter(settings.memo_limit_per_minute)
        log.info("api_started", version=__version__, ready=app.state.scorer is not None)
        yield
        app.state.db.dispose()

    app = FastAPI(title="Sentinel-SME API", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )
    app.include_router(ops)
    app.include_router(router, dependencies=[Depends(require_api_key), Depends(limit_requests)])
    return app
