"""Measure memo faithfulness on a fixed random sample of active companies.

    uv run python -m sentinel.memo.evaluate -n 30

For each company: score it, write the memo, and record whether every figure was traced to
the fact sheet on the first draft, after corrections, or not at all (flagged). Needs a
trained model, the serving store and an LLM key (SENTINEL_GROQ_API_KEY). Writes
``reports/memo_eval.json``, which ``poe results`` copies into docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from typing import Any

from sentinel.api.app import load_scorer
from sentinel.config import Settings, get_settings
from sentinel.llm.client import LLMClient, build_client
from sentinel.log import configure_logging, get_logger
from sentinel.memo.generate import PROMPT_VERSION, MemoResult, generate_memo
from sentinel.serving.scorer import Scorer, fact_sheet

log = get_logger(__name__)


def summarise(results: list[MemoResult]) -> dict[str, Any]:
    """Aggregate memo outcomes; numbers are counted over memos the LLM actually wrote."""
    written = [r for r in results if r.status != "unavailable"]
    statuses = Counter(r.status for r in results)
    numbers = sum(r.verification.numbers for r in written if r.verification)
    verified = sum(r.verification.verified for r in written if r.verification)
    return {
        "memos": len(results),
        "written": len(written),
        "unavailable": statuses["unavailable"],
        "verified_first_draft": sum(
            1 for r in written if r.status == "verified" and r.attempts == 1
        ),
        "verified_after_correction": sum(
            1 for r in written if r.status == "verified" and r.attempts > 1
        ),
        "flagged": statuses["flagged"],
        "numbers_cited": numbers,
        "numbers_traced": verified,
        "numeric_faithfulness": round(verified / numbers, 4) if numbers else None,
        "memo_verified_rate": (round(statuses["verified"] / len(written), 4) if written else None),
        "mean_attempts": (
            round(sum(r.attempts for r in written) / len(written), 2) if written else None
        ),
    }


def run(
    settings: Settings,
    n: int,
    seed: int,
    *,
    scorer: Scorer | None = None,
    llm: LLMClient | None = None,
) -> dict[str, Any]:
    engine = scorer or load_scorer(settings)
    if engine is None:
        raise SystemExit("no model or serving store: run `uv run poe train` and the store build")
    writer = llm or build_client(settings)
    results: list[MemoResult] = []
    skipped = 0
    for number in engine.store.sample_active(n, seed):
        try:
            sheet = fact_sheet(engine.score(number))
        except LookupError:  # e.g. dissolved since the store was built
            skipped += 1
            continue
        result = generate_memo(writer, sheet)
        results.append(result)
        log.info("memo_eval", company=number, status=result.status, attempts=result.attempts)
    report = summarise(results) | {
        "prompt_version": PROMPT_VERSION,
        "seed": seed,
        "skipped": skipped,
    }
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    (settings.reports_dir / "memo_eval.json").write_text(
        json.dumps(report, indent=1) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Measure memo numeric faithfulness")
    parser.add_argument("-n", type=int, default=30)
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    print(json.dumps(run(settings, args.n, args.seed), indent=1))


if __name__ == "__main__":  # pragma: no cover
    main()
