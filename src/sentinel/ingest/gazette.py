"""The Gazette corporate insolvency notices → ``bronze/gazette/notices.parquet``.

The Gazette is the UK's official public record; insolvency appointments and winding-up
orders must be published there. We harvest only the categories that define an insolvency
event (or, for winding-up petitions, signal one), month by month, page by page. Every page
is cached on disk, so a stopped harvest resumes where it left off, and the 10-second crawl
delay in the Gazette's robots.txt is always honoured.
"""

from __future__ import annotations

import argparse
import html
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urlencode

import polars as pl

from sentinel.config import Settings, get_settings
from sentinel.ingest.http import PoliteClient
from sentinel.ingest.sources import Gazette, load_sources
from sentinel.log import configure_logging, get_logger

log = get_logger(__name__)

# "Company Number: 12246752", "Company No. SC123456", "(Company Registration Number 01234567)"
COMPANY_NUMBER = re.compile(
    r"Company\s+(?:Registration\s+)?(?:No\.?|Number)\s*:?\s*([A-Z]{0,2}\s?\d{5,8})", re.I
)
TAG = re.compile(r"<[^>]+>")
NOTICE_ID = re.compile(r"/notice/(\d+)")


def month_windows(start: date, end: date) -> list[tuple[date, date]]:
    windows = []
    current = date(start.year, start.month, 1)
    while current <= end:
        nxt = date(current.year + (current.month == 12), current.month % 12 + 1, 1)  # noqa: PLR2004
        windows.append((max(current, start), min(date.fromordinal(nxt.toordinal() - 1), end)))
        current = nxt
    return windows


def page_url(gazette: Gazette, category: str, window: tuple[date, date], page: int) -> str:
    query = {
        "categorycode": category,
        "start-publish-date": window[0].isoformat(),
        "end-publish-date": window[1].isoformat(),
        "results-page-size": gazette.page_size,
        "results-page": page,
        "sort-by": "oldest-date",
    }
    return f"{gazette.url}?{urlencode(query)}"


def normalise_number(raw: str) -> str:
    """Companies House numbers are 8 characters: zero-pad digits after any prefix (SC, NI…)."""
    raw = raw.replace(" ", "").upper()
    prefix = re.match(r"[A-Z]*", raw).group(0)  # type: ignore[union-attr]
    digits = raw[len(prefix) :]
    return prefix + digits.zfill(8 - len(prefix))


def parse_entry(entry: dict[str, Any], category: str, kind: str) -> dict[str, Any]:
    text = html.unescape(TAG.sub(" ", str(entry.get("content", ""))))
    match = COMPANY_NUMBER.search(text)
    notice = NOTICE_ID.search(str(entry.get("id", "")))
    return {
        "notice_id": int(notice.group(1)) if notice else None,
        "category": category,
        "kind": kind,
        "notice_code": entry.get("f:notice-code"),
        "published": datetime.fromisoformat(str(entry["published"])[:19]).date(),
        "company_name": str(entry.get("title", "")).strip(),
        "company_number": normalise_number(match.group(1)) if match else None,
    }


class BadPageError(ValueError):
    """A results page came back empty or not JSON."""


def split_window(window: tuple[date, date]) -> list[tuple[date, date]]:
    """Two halves of a date window (one-day windows cannot be split)."""
    first, last = window
    if first >= last:
        return []
    middle = date.fromordinal((first.toordinal() + last.toordinal()) // 2)
    return [(first, middle), (date.fromordinal(middle.toordinal() + 1), last)]


def _harvest_window(
    client: PoliteClient, gazette: Gazette, category: str, kind: str, window: tuple[date, date]
) -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    page, pages, total = 1, 1, 0
    while page <= pages:
        url = page_url(gazette, category, window, page)
        try:
            data: Any = client.get(url).json()
        except ValueError as exc:
            raise BadPageError(url) from exc
        total = int(data.get("f:total", 0))
        pages = max(1, -(-total // gazette.page_size))
        entries = data.get("entry") or []
        entries = entries if isinstance(entries, list) else [entries]
        rows.extend(parse_entry(e, category, kind) for e in entries)
        page += 1
    return rows, total


def harvest(client: PoliteClient, gazette: Gazette) -> list[dict[str, Any]]:
    """Every notice, month by month. A page the CDN serves empty (seen in production: a
    cached zero-byte 200) is worked around by re-asking for the window in two halves,
    whose URLs differ and so miss the bad cached copy; the half-window rows replace the
    whole window's, so nothing is counted twice."""
    rows: list[dict[str, Any]] = []
    for category, meta in gazette.categories.items():
        pending = month_windows(gazette.start, gazette.end)
        while pending:
            window = pending.pop(0)
            try:
                found, total = _harvest_window(client, gazette, category, meta.kind, window)
            except BadPageError as exc:
                halves = split_window(window)
                log.warning("gazette_bad_page", url=str(exc), retry_as=len(halves))
                if not halves:
                    raise
                pending[:0] = halves
                continue
            rows.extend(found)
            log.info("gazette_window", category=meta.kind, month=str(window[0])[:7], total=total)
    return rows


def run(settings: Settings) -> pl.DataFrame:
    sources = load_sources(settings.configs_dir / "sources.yaml")
    client = PoliteClient(settings.raw_dir / ".http-cache", sources.user_agent)
    try:
        rows = harvest(client, sources.gazette)
    finally:
        client.close()
    frame = pl.DataFrame(rows).unique(subset=["notice_id", "category"]).sort("published")
    out = settings.bronze_dir / "gazette" / "notices.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out)
    log.info(
        "gazette_done",
        notices=frame.height,
        with_number=frame["company_number"].is_not_null().sum(),
    )
    return frame


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Harvest Gazette insolvency notices").parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    run(settings)


if __name__ == "__main__":  # pragma: no cover
    main()
