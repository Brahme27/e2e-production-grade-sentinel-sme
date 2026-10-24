"""Prefect flows: the pipeline on a schedule, with retries and a run history.

Each flow is a thin wrapper around a plain function that is unit-tested on its own; Prefect
adds scheduling, retries, logging and a UI. ``python -m sentinel.flows serve`` starts a
long-running process that runs the scheduled deployments (the ``scheduler`` container).

    ingest-public-data       monthly   register snapshot, accounts index, Gazette, Bank Rate
    refresh-serving-store    monthly   rebuild serving.duckdb from the lake
    batch-score-portfolios   weekly    rescore every watchlist; post 2+ band jumps to a webhook
    monitor                  monthly   drift (PSI + Evidently) and realised-performance backtest
    build-dataset, train-and-register  on demand (a person decides when to retrain)
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any, cast

import httpx
from prefect import flow, serve, task
from prefect.deployments.runner import RunnerDeployment
from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel import dataset, portfolio
from sentinel.config import Settings, get_settings
from sentinel.ingest import accounts_index, gazette, macro, register
from sentinel.log import get_logger
from sentinel.models import train
from sentinel.monitoring import backtest, drift
from sentinel.serving import store

log = get_logger(__name__)


@task(retries=2, retry_delay_seconds=600)
def _ingest(step: str) -> None:
    settings = get_settings()
    {
        "register": register.run,
        "accounts_index": accounts_index.run,
        "gazette": gazette.run,
        "macro": macro.run,
    }[step](settings)


@flow(name="ingest-public-data")
def ingest_flow() -> None:
    for step in ("register", "accounts_index", "gazette", "macro"):
        _ingest(step)


@flow(name="build-dataset")
def dataset_flow(force: bool = False) -> None:
    dataset.main(["all", *(["--force"] if force else [])])


@flow(name="train-and-register")
def train_flow(trials: int = 30) -> dict[str, Any]:
    return train.run(get_settings(), trials)


@flow(name="refresh-serving-store")
def serving_flow() -> None:
    store.build(get_settings())


def score_all_portfolios(settings: Settings) -> list[dict[str, Any]]:
    """Rescore every portfolio; return the migration alerts (also posted to the webhook)."""
    from sentinel.api.app import load_scorer  # noqa: PLC0415 - avoids importing FastAPI at module load

    scorer = load_scorer(settings)
    if scorer is None:
        raise RuntimeError("no model bundle or serving store: train and build them first")
    engine = portfolio.make_engine(settings.database_url)
    with Session(engine) as session:
        ids = list(session.scalars(select(portfolio.Portfolio.id)))
    alerts = []
    for portfolio_id in ids:
        run_id = portfolio.start_run(engine, portfolio_id)
        portfolio.execute_run(engine, run_id, scorer.score)
        for alert in portfolio.migrations(engine, portfolio_id)["alerts"]:
            alerts.append({"portfolio": portfolio_id} | alert)
    if alerts and settings.alert_webhook_url is not None:
        notify(settings.alert_webhook_url.get_secret_value(), alerts)
    log.info("batch_scored", portfolios=len(ids), alerts=len(alerts))
    return alerts


def notify(url: str, alerts: list[dict[str, Any]]) -> None:
    """Slack/Teams-style webhook: one line per company that jumped two or more bands."""
    lines = [
        f"{a['company_name'] or a['company_number']}: {a['from']} → {a['to']} (PD {a['pd_to']:.1%})"
        for a in alerts
    ]
    response = httpx.post(
        url, json={"text": "Sentinel-SME risk-band alerts\n" + "\n".join(lines)}, timeout=20
    )
    response.raise_for_status()


@flow(name="batch-score-portfolios")
def batch_score_flow() -> list[dict[str, Any]]:
    return score_all_portfolios(get_settings())


@flow(name="monitor")
def monitoring_flow() -> dict[str, Any]:
    settings = get_settings()
    return {"drift": drift.run(settings), "backtest": backtest.run(settings)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run or schedule Sentinel flows")
    parser.add_argument(
        "command", choices=["serve", "ingest", "dataset", "train", "serving", "batch", "monitor"]
    )
    args = parser.parse_args(argv)
    if args.command == "serve":
        schedules: list[tuple[Any, str, str | None]] = [
            (ingest_flow, "monthly", "0 2 3 * *"),
            (serving_flow, "monthly", "0 6 4 * *"),
            (batch_score_flow, "weekly", "0 7 * * 1"),
            (monitoring_flow, "monthly", "0 8 5 * *"),
            (dataset_flow, "on-demand", None),
            (train_flow, "on-demand", None),
        ]
        deployments = [
            cast(RunnerDeployment, f.to_deployment(name=name, cron=cron))
            for f, name, cron in schedules
        ]
        serve(*deployments)
        return
    commands: dict[str, Callable[[], Any]] = {
        "ingest": ingest_flow,
        "dataset": dataset_flow,
        "train": train_flow,
        "serving": serving_flow,
        "batch": batch_score_flow,
        "monitor": monitoring_flow,
    }
    commands[args.command]()


if __name__ == "__main__":  # pragma: no cover
    main()
