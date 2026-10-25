"""Foundation tests: settings, logging, API basics, LLM router wiring (no network)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sentinel.api.app import create_app
from sentinel.api.limits import SlidingWindowLimiter
from sentinel.config import Settings, get_settings
from sentinel.llm.client import LLMClient
from sentinel.log import configure_logging, get_logger


def test_settings_env_override_and_secret_masking(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SENTINEL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SENTINEL_GROQ_API_KEY", "secret-value")
    s = Settings()
    assert s.data_dir == tmp_path
    assert "secret-value" not in repr(s)
    monkeypatch.setenv("SENTINEL_API_KEY", "  ")
    assert Settings().api_key is None  # blank in .env means unset, not an empty key
    assert get_settings() is get_settings()


@pytest.mark.parametrize("json_logs", [True, False])
def test_logging(capsys: pytest.CaptureFixture[str], json_logs: bool) -> None:
    configure_logging("INFO", json_logs)
    get_logger("t").info("hello", n=1)
    assert "hello" in capsys.readouterr().out


def test_api_ops_and_key(tmp_path: Path) -> None:
    settings = Settings(
        api_key="k",
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "art",
        database_url=f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
    )
    with TestClient(create_app(settings, llm=LLMClient(None, tmp_path / "llm"))) as c:
        assert c.get("/health").json() == {"status": "ok"}
        assert c.get("/ready").status_code == 503  # no model trained in this folder
        assert c.get("/v1/model/card").status_code == 401
        assert c.get("/v1/model/card", headers={"X-API-Key": "wrong"}).status_code == 401
        assert (
            c.get("/v1/model/card", headers={"X-API-Key": "k"}).json()["name"] == "sentinel-pd-12m"
        )
        assert "python_info" in c.get("/metrics").text


def test_sliding_window_limiter() -> None:
    limiter = SlidingWindowLimiter(per_minute=2)
    assert limiter.allow("a", now=0.0) == (True, 0)
    assert limiter.allow("a", now=10.0) == (True, 0)
    allowed, retry_after = limiter.allow("a", now=20.0)
    assert not allowed and 40 <= retry_after <= 41  # the first hit leaves the window at 60 s
    assert limiter.allow("b", now=20.0)[0]  # callers are counted separately
    assert limiter.allow("a", now=60.0)[0]


def test_api_rate_limit(tmp_path: Path) -> None:
    settings = Settings(
        rate_limit_per_minute=2,
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "art",
        database_url=f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
    )
    with TestClient(create_app(settings, llm=LLMClient(None, tmp_path / "llm"))) as c:
        assert [c.get("/v1/model/card").status_code for _ in range(3)] == [200, 200, 429]
        assert c.get("/v1/model/card").headers["Retry-After"]
        assert c.get("/health").status_code == 200  # ops endpoints are never limited
        # no key configured: an unchecked header must not open a fresh bucket per value
        fresh = c.get("/v1/model/card", headers={"X-API-Key": "made-up-1"})
        assert fresh.status_code == 429


def test_database_url_from_rds_managed_secret() -> None:
    settings = Settings(
        db_host="db.internal", db_credentials='{"username": "sentinel", "password": "p@ss/word"}'
    )
    assert (
        settings.database_url
        == "postgresql+psycopg://sentinel:p%40ss%2Fword@db.internal:5432/sentinel"
    )
    assert Settings(db_host="db.internal").database_url.startswith("sqlite:///")  # secret missing
