"""Central configuration: typed settings from environment variables / .env (prefix SENTINEL_)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    env: Literal["local", "dev", "prod", "test"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_json: bool = False
    random_seed: int = 42

    data_dir: Path = Field(default=PROJECT_ROOT / "data")
    artifacts_dir: Path = Field(default=PROJECT_ROOT / "artifacts")
    configs_dir: Path = Field(default=PROJECT_ROOT / "configs")
    # committed evaluation and monitoring reports (every README number comes from here)
    reports_dir: Path = Field(default=PROJECT_ROOT / "reports")
    llm_config_path: Path = Field(default=PROJECT_ROOT / "configs" / "litellm.yaml")
    # every LLM reply is cached here (committed), so tests and CI replay without a key
    llm_cache_dir: Path = Field(default=PROJECT_ROOT / "cache" / "llm")
    # parallel downloads from the Wayback Machine (each connection is throttled to ~150 KB/s)
    download_workers: int = 3
    # concurrent range requests when fetching individual accounts documents
    document_workers: int = 8

    @property
    def raw_dir(self) -> Path:  # downloaded bytes, exactly as served
        return self.data_dir / "raw"

    @property
    def bronze_dir(self) -> Path:  # parsed into tables, nothing derived
        return self.data_dir / "bronze"

    @property
    def silver_dir(self) -> Path:  # cleaned, joined, point-in-time correct
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:  # model-ready observations
        return self.data_dir / "gold"

    # portfolios and scoring runs (SQLite locally, Postgres in Docker / RDS on AWS)
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'artifacts' / 'sentinel.db').as_posix()}"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    # on AWS: RDS host + the RDS-managed secret (JSON with username/password) instead of a URL
    db_host: str | None = None
    db_credentials: SecretStr | None = None

    @field_validator(
        "groq_api_key", "api_key", "alert_webhook_url", "db_credentials", mode="before"
    )
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        """`SENTINEL_API_KEY=` (blank, as in .env.example) means "not set", never "the key
        is the empty string"."""
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _database_from_rds_secret(self) -> Settings:
        if self.db_host and self.db_credentials:
            creds = json.loads(self.db_credentials.get_secret_value())
            user, password = quote_plus(creds["username"]), quote_plus(creds["password"])
            self.database_url = (
                f"postgresql+psycopg://{user}:{password}@{self.db_host}:5432/sentinel"
            )
        return self

    @property
    def serving_db(self) -> Path:
        return self.data_dir / "serving" / "serving.duckdb"

    # optional Slack/Teams incoming-webhook URL for risk-band migration alerts
    alert_webhook_url: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    api_key: SecretStr | None = None  # when set, /v1 endpoints need header X-API-Key
    rate_limit_per_minute: int = Field(default=600, ge=1)  # per caller, every /v1 endpoint
    memo_limit_per_minute: int = Field(default=10, ge=1)  # per caller, memos (LLM calls)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
