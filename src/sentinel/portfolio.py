"""Portfolios (watchlists): store companies, score them in runs, report band migrations.

A credit team uploads its customers; every run scores each one and stores PD and band.
Comparing the latest two runs gives *migrations*. A company jumping two or more bands
(e.g. low → high) is the alert the plan asks for, the signal to review a credit limit now.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
    event,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from sentinel.log import get_logger

log = get_logger(__name__)
BAND_ORDER = {"low": 0, "watch": 1, "high": 2, "critical": 3}
ALERT_JUMP = 2
MAX_COMPANIES = 500
LGD = 0.70  # loss given default for unsecured trade credit (stated assumption)


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class Portfolio(Base):
    __tablename__ = "portfolios"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Member(Base):
    __tablename__ = "portfolio_members"
    portfolio_id: Mapped[str] = mapped_column(ForeignKey("portfolios.id"), primary_key=True)
    company_number: Mapped[str] = mapped_column(String(8), primary_key=True)
    exposure: Mapped[float | None] = mapped_column(Float, nullable=True)  # £ owed / credit limit


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    portfolio_id: Mapped[str] = mapped_column(ForeignKey("portfolios.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running")
    scored: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)


class Score(Base):
    __tablename__ = "run_scores"
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    company_number: Mapped[str] = mapped_column(String(8), primary_key=True)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pd_12m: Mapped[float | None] = mapped_column(Float, nullable=True)
    band: Mapped[str | None] = mapped_column(String(16), nullable=True)
    error: Mapped[str | None] = mapped_column(String(200), nullable=True)


def make_engine(url: str) -> Engine:
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":  # enforce foreign keys like Postgres does

        @event.listens_for(engine, "connect")
        def _foreign_keys(connection: Any, _record: Any) -> None:
            connection.execute("PRAGMA foreign_keys = ON")

    Base.metadata.create_all(engine)
    return engine


def create_portfolio(
    engine: Engine, name: str, numbers: list[str], exposures: dict[str, float] | None = None
) -> str:
    unique = sorted({n.strip().upper() for n in numbers if n.strip()})[:MAX_COMPANIES]
    exposures = exposures or {}
    portfolio_id = uuid.uuid4().hex
    with Session(engine) as session, session.begin():
        session.add(Portfolio(id=portfolio_id, name=name))
        session.flush()  # no relationship() links the tables, so order the inserts by hand
        session.add_all(
            Member(portfolio_id=portfolio_id, company_number=n, exposure=exposures.get(n))
            for n in unique
        )
    return portfolio_id


def list_portfolios(engine: Engine) -> list[dict[str, Any]]:
    with Session(engine) as session:
        rows = session.scalars(select(Portfolio).order_by(Portfolio.created_at.desc()))
        return [{"id": p.id, "name": p.name, "created_at": p.created_at.isoformat()} for p in rows]


def start_run(engine: Engine, portfolio_id: str) -> str:
    run_id = uuid.uuid4().hex
    with Session(engine) as session, session.begin():
        if session.get(Portfolio, portfolio_id) is None:
            raise KeyError(portfolio_id)
        session.add(Run(id=run_id, portfolio_id=portfolio_id))
    return run_id


def execute_run(engine: Engine, run_id: str, score: Callable[[str], dict[str, Any]]) -> None:
    """Score every member; one company's failure never stops the run."""
    with Session(engine) as session:
        run = session.get(Run, run_id)
        if run is None:
            raise KeyError(run_id)
        numbers = list(
            session.scalars(
                select(Member.company_number).where(Member.portfolio_id == run.portfolio_id)
            )
        )
    scored = failed = 0
    for number in numbers:
        try:
            result = score(number)
            row = Score(
                run_id=run_id,
                company_number=number,
                company_name=result.get("company_name"),
                pd_12m=result["pd_12m"],
                band=result["band"],
            )
            scored += 1
        except LookupError:
            row = Score(run_id=run_id, company_number=number, error="not on the register")
            failed += 1
        except Exception as exc:
            log.warning("portfolio_score_failed", company=number, error=str(exc)[:200])
            row = Score(run_id=run_id, company_number=number, error=str(exc)[:200])
            failed += 1
        with Session(engine) as session, session.begin():
            session.add(row)
    with Session(engine) as session, session.begin():
        run = session.get(Run, run_id)
        assert run is not None  # noqa: S101 - checked above
        run.status, run.scored, run.failed, run.finished_at = "done", scored, failed, _now()


def _completed_runs(session: Session, portfolio_id: str) -> list[Run]:
    return list(
        session.scalars(
            select(Run)
            .where(Run.portfolio_id == portfolio_id, Run.status == "done")
            .order_by(Run.finished_at.desc())
        )
    )


def view(engine: Engine, portfolio_id: str) -> dict[str, Any]:
    with Session(engine) as session:
        portfolio = session.get(Portfolio, portfolio_id)
        if portfolio is None:
            raise KeyError(portfolio_id)
        runs = list(
            session.scalars(
                select(Run).where(Run.portfolio_id == portfolio_id).order_by(Run.started_at.desc())
            )
        )
        latest = runs[0] if runs else None
        scores = (
            list(session.scalars(select(Score).where(Score.run_id == latest.id))) if latest else []
        )
        ranked = sorted(scores, key=lambda s: -s.pd_12m if s.pd_12m is not None else 1.0)
        exposures = {
            m.company_number: m.exposure
            for m in session.scalars(select(Member).where(Member.portfolio_id == portfolio_id))
        }
        rows: list[dict[str, Any]] = []
        for s in ranked:  # riskiest first; companies that failed to score go last
            exposure = exposures.get(s.company_number)
            expected_loss = (
                s.pd_12m * exposure * LGD if s.pd_12m is not None and exposure is not None else None
            )
            rows.append(
                {
                    "company_number": s.company_number,
                    "company_name": s.company_name,
                    "pd_12m": s.pd_12m,
                    "band": s.band,
                    "exposure": exposure,
                    "expected_loss": expected_loss,
                    "error": s.error,
                }
            )
        members = len(exposures)
        total_el = sum(r["expected_loss"] or 0.0 for r in rows)
        return {
            "id": portfolio.id,
            "name": portfolio.name,
            "companies": members,
            "lgd": LGD,
            "expected_loss_12m": total_el
            if any(r["expected_loss"] is not None for r in rows)
            else None,
            "latest_run": {
                "id": latest.id,
                "status": latest.status,
                "scored": latest.scored,
                "failed": latest.failed,
                "started_at": latest.started_at.isoformat(),
            }
            if latest
            else None,
            "scores": rows,
        }


def migrations(engine: Engine, portfolio_id: str) -> dict[str, Any]:
    """Band changes between the two most recent completed runs."""
    with Session(engine) as session:
        runs = _completed_runs(session, portfolio_id)[:2]
        if len(runs) < 2:  # noqa: PLR2004
            return {"runs_compared": len(runs), "changes": [], "alerts": []}
        current, before = (
            {
                s.company_number: s
                for s in session.scalars(select(Score).where(Score.run_id == r.id))
            }
            for r in runs
        )
    changes: list[dict[str, Any]] = []
    for number, now in current.items():
        then = before.get(number)
        if not (now.band and then and then.band) or now.band == then.band:
            continue
        jump = BAND_ORDER[now.band] - BAND_ORDER[then.band]
        changes.append(
            {
                "company_number": number,
                "company_name": now.company_name,
                "from": then.band,
                "to": now.band,
                "jump": jump,
                "pd_from": then.pd_12m,
                "pd_to": now.pd_12m,
            }
        )
    changes.sort(key=lambda c: -c["jump"])
    return {
        "runs_compared": 2,
        "changes": changes,
        "alerts": [c for c in changes if c["jump"] >= ALERT_JUMP],
    }
