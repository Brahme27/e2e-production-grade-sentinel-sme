"""Keep tests hermetic: never read the developer's .env (real API keys) or SENTINEL_* vars."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from sentinel.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _no_local_secrets(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in list(os.environ):
        if name.startswith("SENTINEL_"):
            monkeypatch.delenv(name)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
