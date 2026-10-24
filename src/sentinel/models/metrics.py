"""Population-weighted metrics for a case–control sample.

Controls in the sample stand for ~1/rate companies each, so every metric takes the sampling
weights; unweighted numbers on this sample would overstate precision and the base rate.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

Array = NDArray[np.float64]


def weighted_auc(y: Array, score: Array, w: Array) -> float:
    return float(roc_auc_score(y, score, sample_weight=w))


def weighted_pr_auc(y: Array, score: Array, w: Array) -> float:
    return float(average_precision_score(y, score, sample_weight=w))


def ks_statistic(y: Array, score: Array, w: Array) -> float:
    fpr, tpr, _ = roc_curve(y, score, sample_weight=w)
    return float(np.max(tpr - fpr))


def capture_rate(y: Array, score: Array, w: Array, top: float = 0.10) -> float:
    """Share of (weighted) events in the riskiest ``top`` share of the (weighted) population."""
    order = np.argsort(-score, kind="stable")
    cumulative = np.cumsum(w[order]) / w.sum()
    in_top = cumulative <= top
    return float((w[order] * y[order])[in_top].sum() / (w * y).sum())


def base_rate(y: Array, w: Array) -> float:
    return float((w * y).sum() / w.sum())


def brier(y: Array, p: Array, w: Array) -> float:
    return float(np.average((p - y) ** 2, weights=w))


def calibration_bins(y: Array, p: Array, w: Array, bins: int = 10) -> list[dict[str, float]]:
    """Reliability table on (weighted) quantile bins of the prediction."""
    order = np.argsort(p, kind="stable")
    cumulative = np.cumsum(w[order]) / w.sum()
    edges = np.minimum((cumulative * bins).astype(int), bins - 1)
    table = []
    for b in range(bins):
        idx = order[edges == b]
        if idx.size == 0:
            continue
        weight = w[idx].sum()
        table.append(
            {
                "bin": b,
                "predicted": float(np.average(p[idx], weights=w[idx])),
                "observed": float(np.average(y[idx], weights=w[idx])),
                "weight": float(weight),
            }
        )
    return table


def expected_calibration_error(y: Array, p: Array, w: Array, bins: int = 10) -> float:
    table = calibration_bins(y, p, w, bins)
    total = sum(row["weight"] for row in table)
    return float(
        sum(row["weight"] / total * abs(row["predicted"] - row["observed"]) for row in table)
    )


def summary(y: Array, score: Array, w: Array) -> dict[str, float]:
    return {
        "auc": round(weighted_auc(y, score, w), 4),
        "pr_auc": round(weighted_pr_auc(y, score, w), 4),
        "ks": round(ks_statistic(y, score, w), 4),
        "capture_top10": round(capture_rate(y, score, w, 0.10), 4),
        "capture_top5": round(capture_rate(y, score, w, 0.05), 4),
        "base_rate": round(base_rate(y, w), 5),
    }
