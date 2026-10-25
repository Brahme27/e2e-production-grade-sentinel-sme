"""Polite HTTP: robots.txt (including Crawl-delay), per-host delay, retries, a disk cache for
small responses, resumable streaming downloads for big files, and byte-range reads.

Every source here is a public service run on public money. The client never hits a host
faster than its robots.txt asks, caches everything it can, and resumes interrupted
downloads instead of starting again.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from sentinel.log import get_logger

log = get_logger(__name__)

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
HTTP_OK = 200
HTTP_PARTIAL = 206
HTTP_RANGE_NOT_SATISFIABLE = 416
HTTP_SERVER_ERROR = 500
CHUNK_BYTES = 1 << 20


class FetchError(RuntimeError):
    """A URL could not be fetched (robots.txt, a 4xx, or retries exhausted)."""


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    content: bytes
    from_cache: bool

    def json(self) -> object:
        return json.loads(self.content)


def _write_durably(path: Path, content: bytes) -> None:
    """Write via a temp file, flushed to disk before the rename. Rename alone is atomic, but
    after a sudden reboot it can survive while the data does not (an empty file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    tmp.replace(path)


class PoliteClient:
    def __init__(
        self,
        cache_dir: Path,
        user_agent: str,
        *,
        delay_seconds: float = 1.0,
        host_delays: dict[str, float] | None = None,
        timeout_seconds: float = 120.0,
        max_retries: int = 4,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cache_dir = cache_dir
        self.user_agent = user_agent
        self.delay_seconds = delay_seconds
        self.host_delays = host_delays or {}
        self.max_retries = max_retries
        self._sleep = sleep
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser | None] = {}
        self._client = httpx.Client(
            headers={"User-Agent": user_agent},
            timeout=timeout_seconds,
            follow_redirects=True,
            transport=transport,
        )

    # ------------------------------------------------------------------ politeness
    def _robots_for(self, url: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        host = f"{parts.scheme}://{parts.netloc}"
        if host not in self._robots:
            try:
                response = self._client.get(f"{host}/robots.txt")
            except httpx.HTTPError as exc:  # unreachable: treat as "ask again later"
                raise FetchError(f"robots.txt unreachable for {host}: {exc}") from exc
            parser: RobotFileParser | None = RobotFileParser()
            if response.status_code == HTTP_OK:
                parser.parse(response.text.splitlines())  # type: ignore[union-attr]
            elif response.status_code >= HTTP_SERVER_ERROR:  # RFC 9309: assume disallow
                parser.parse(["User-agent: *", "Disallow: /"])  # type: ignore[union-attr]
            else:  # 4xx: no robots.txt
                parser = None
            self._robots[host] = parser
        return self._robots[host]

    def allowed(self, url: str) -> bool:
        robots = self._robots_for(url)
        return robots is None or robots.can_fetch(self.user_agent, url)

    def delay_for(self, url: str) -> float:
        """Our delay for this host, or the host's own Crawl-delay if that is longer."""
        robots = self._robots_for(url)
        crawl_delay = robots.crawl_delay(self.user_agent) if robots else None
        ours = self.host_delays.get(urlsplit(url).netloc, self.delay_seconds)
        return max(ours, float(crawl_delay or 0))

    def _wait_turn(self, url: str) -> None:
        host = urlsplit(url).netloc
        delay = self.delay_for(url)
        last = self._last_hit.get(host)
        if last is not None:
            remaining = delay - (time.monotonic() - last)
            if remaining > 0:
                self._sleep(remaining)
        self._last_hit[host] = time.monotonic()

    def _check(self, url: str) -> None:
        if not self.allowed(url):
            raise FetchError(f"robots.txt disallows {url}")

    # ------------------------------------------------------------------ cached GET
    def _cache_path(self, url: str) -> Path:
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.cache_dir / key[:2] / f"{key}.bin"

    def get(self, url: str, *, use_cache: bool = True) -> Response:
        path = self._cache_path(url)
        # an empty entry is a write that a power cut or reboot interrupted: fetch it again
        if use_cache and path.exists() and path.stat().st_size > 0:
            return Response(url, HTTP_OK, path.read_bytes(), from_cache=True)
        self._check(url)
        response = self._request(url, {})
        _write_durably(path, response.content)
        return Response(url, response.status_code, response.content, from_cache=False)

    def _request(self, url: str, headers: dict[str, str]) -> httpx.Response:
        last_error = ""
        for attempt in range(self.max_retries + 1):
            self._wait_turn(url)
            try:
                response = self._client.get(url, headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code in (HTTP_OK, HTTP_PARTIAL):
                    return response
                last_error = f"HTTP {response.status_code}"
                if response.status_code not in RETRY_STATUSES:
                    break
            backoff = self.delay_for(url) * (2**attempt)
            log.warning("http_retry", url=url, attempt=attempt + 1, error=last_error)
            self._sleep(backoff)
        raise FetchError(f"could not fetch {url}: {last_error}")

    # ------------------------------------------------------------------ big files
    def download(self, url: str, dest: Path) -> Path:
        """Stream ``url`` to ``dest``; an interrupted download resumes from ``dest.part``."""
        if dest.exists():
            return dest
        self._check(url)
        part = dest.with_suffix(dest.suffix + ".part")
        part.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(self.max_retries + 1):
            have = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={have}-"} if have else {}
            self._wait_turn(url)
            try:
                with self._client.stream("GET", url, headers=headers) as response:
                    if response.status_code == HTTP_RANGE_NOT_SATISFIABLE:  # already complete
                        break
                    if response.status_code not in (HTTP_OK, HTTP_PARTIAL):
                        raise FetchError(f"HTTP {response.status_code} for {url}")
                    mode = "ab" if response.status_code == HTTP_PARTIAL else "wb"
                    with part.open(mode) as handle:
                        for chunk in response.iter_bytes(CHUNK_BYTES):
                            handle.write(chunk)
                break
            except (httpx.HTTPError, FetchError) as exc:
                log.warning("download_retry", url=url, attempt=attempt + 1, error=str(exc))
                if attempt == self.max_retries:
                    raise FetchError(f"could not download {url}: {exc}") from exc
                self._sleep(self.delay_for(url) * (2**attempt))
        part.replace(dest)
        log.info("downloaded", url=url, mb=round(dest.stat().st_size / 1e6, 1))
        return dest

    def size(self, url: str) -> int:
        self._check(url)
        self._wait_turn(url)
        response = self._client.head(url)
        if response.status_code != HTTP_OK:
            raise FetchError(f"HEAD {url}: HTTP {response.status_code}")
        return int(response.headers["content-length"])

    def read_range(self, url: str, start: int, end: int) -> bytes:
        """Bytes ``start..end`` inclusive (one HTTP range request)."""
        self._check(url)
        response = self._request(url, {"Range": f"bytes={start}-{end}"})
        if response.status_code != HTTP_PARTIAL:
            raise FetchError(f"{url} ignored the Range header (HTTP {response.status_code})")
        return response.content

    def close(self) -> None:
        self._client.close()
