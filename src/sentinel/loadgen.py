"""Load test the scoring API: cold (first look-up) and warm (repeat) latency, throughput.

    uv run python -m sentinel.loadgen --api http://localhost:8000 -n 200 -c 8

Companies are drawn at random from the serving store. Phase 1 scores each once ("cold":
includes the live fetch of its latest accounts). Phase 2 rescores the same companies with
``fresh=true`` ("warm": the document is cached on disk, the model runs again), which is the
steady state the plan's target refers to (p95 < 150 ms).
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import numpy as np

from sentinel.config import get_settings
from sentinel.serving.store import ServingStore


def sample_companies(n: int, seed: int) -> list[str]:
    store = ServingStore(get_settings().serving_db)
    try:
        return store.sample_active(n, seed)
    finally:
        store.close()


def _phase(
    client: httpx.Client, numbers: list[str], concurrency: int, fresh: bool
) -> dict[str, Any]:
    def call(number: str) -> tuple[float, int]:
        started = time.perf_counter()
        resp = client.get(f"/v1/companies/{number}/score", params={"fresh": str(fresh).lower()})
        return time.perf_counter() - started, resp.status_code

    wall = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(call, numbers))
    elapsed = time.perf_counter() - wall
    latencies = np.array([r[0] for r in results if r[1] == 200]) * 1000  # noqa: PLR2004
    return {
        "requests": len(numbers),
        "ok": int(latencies.size),
        "rps": round(len(numbers) / elapsed, 1),
        "p50_ms": round(float(np.percentile(latencies, 50)), 1) if latencies.size else None,
        "p95_ms": round(float(np.percentile(latencies, 95)), 1) if latencies.size else None,
    }


def run(api: str, n: int, concurrency: int, api_key: str | None, seed: int) -> dict[str, Any]:
    numbers = sample_companies(n, seed)
    headers = {"X-API-Key": api_key} if api_key else {}
    with httpx.Client(base_url=api, headers=headers, timeout=60) as client:
        return {
            "cold": _phase(client, numbers, concurrency, fresh=True),
            "warm": _phase(client, numbers, concurrency, fresh=True),
        }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Load test the scoring API")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("-n", type=int, default=200)
    parser.add_argument("-c", type=int, default=8)
    parser.add_argument("--api-key", default="local-dev-key")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.api, args.n, args.c, args.api_key, args.seed), indent=1))


if __name__ == "__main__":  # pragma: no cover
    main()
