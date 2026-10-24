"""Typed view of ``configs/sources.yaml``."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel


class Snapshot(BaseModel):
    date: date
    wayback: str | None = None  # Wayback timestamp; None = download from Companies House
    landmark: bool = False


class MonthRange(BaseModel):
    start: str  # YYYY-MM
    end: str

    def months(self) -> list[date]:
        year, month = (int(x) for x in self.start.split("-"))
        end_year, end_month = (int(x) for x in self.end.split("-"))
        out = []
        while (year, month) <= (end_year, end_month):
            out.append(date(year, month, 1))
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)  # noqa: PLR2004
        return out


class GazetteCategory(BaseModel):
    kind: str
    label: str


class Gazette(BaseModel):
    url: str
    start: date
    end: date
    page_size: int = 100
    categories: dict[str, GazetteCategory]


class Sources(BaseModel):
    user_agent: str
    register_snapshots: list[Snapshot]
    register_url: str
    wayback_url: str
    accounts_monthly_url: str
    accounts_recent_url: str
    accounts_archived_until: date
    accounts_months: MonthRange
    gazette: Gazette
    boe_bank_rate_url: str

    def snapshot_url(self, snapshot: Snapshot) -> str:
        official = self.register_url.format(date=snapshot.date.isoformat())
        if snapshot.wayback is None:
            return official
        return self.wayback_url.format(timestamp=snapshot.wayback, url=official)

    def accounts_url(self, month: date) -> str:
        template = (
            self.accounts_monthly_url
            if month <= self.accounts_archived_until
            else self.accounts_recent_url
        )
        return template.format(month=month.strftime("%B%Y"))

    @property
    def landmarks(self) -> list[date]:
        return [s.date for s in self.register_snapshots if s.landmark]


def load_sources(path: Path) -> Sources:
    return Sources.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
