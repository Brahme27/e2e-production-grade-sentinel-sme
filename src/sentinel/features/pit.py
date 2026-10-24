"""Point-in-time joins: the only way feature code may read time-stamped sources (ADR 0003).

Every source row has an ``available_from`` date: when the outside world could first have
known it. For an observation date ``t0`` we keep only rows available on or before ``t0``.
"""

from __future__ import annotations

from datetime import date

import polars as pl


def available_by(frame: pl.LazyFrame, t0: date, available: str = "available_from") -> pl.LazyFrame:
    """Rows known on or before ``t0``."""
    return frame.filter(pl.col(available) <= t0)


def pit_latest(
    frame: pl.LazyFrame,
    t0: date,
    *,
    key: str = "company_number",
    available: str = "available_from",
    order: tuple[str, ...] = (),
) -> pl.LazyFrame:
    """Per ``key``, the most recent row known on or before ``t0``.

    ``order`` breaks ties between rows available on the same day (e.g. the made-up date,
    so that of two accounts filed in the same month, the later period wins).
    """
    sort_by = [available, *order]
    return (
        available_by(frame, t0, available).sort(sort_by).group_by(key, maintain_order=True).last()
    )


def pit_window(
    frame: pl.LazyFrame, t0: date, days: int, *, available: str = "available_from"
) -> pl.LazyFrame:
    """Rows known in the ``days`` before ``t0`` (inclusive of ``t0``)."""
    start = date.fromordinal(t0.toordinal() - days)
    return frame.filter((pl.col(available) > start) & (pl.col(available) <= t0))
