"""Risk bands with a coverage guarantee (label-conditional split conformal, weighted).

Why not plain conformal classification? With ~0.5% of firms failing in a year, a 90%
prediction set is almost always just {"won't fail"}: correct for the population, useless
for credit. A credit team's question is different: *of the firms that will fail, how many
does the band catch?* Label-conditional (Mondrian) conformal answers exactly that:

- ``watch`` threshold: the (weighted) 10th percentile of calibrated PD among firms that DID
  fail in the calibration year → future failures land at or above it with ≥ 90%
  probability (exchangeability permitting).
- ``high`` threshold: the (weighted) 90th percentile of PD among firms that did NOT fail →
  at most ~10% of survivors are ever flagged "high".
- ``critical`` threshold: the 97.5th percentile among firms that did NOT fail → at most
  ~2.5% of survivors are ever banded "critical".

Thresholds are computed per group (e.g. SIC section), with a pooled fallback for small
groups, so each sector gets its own guarantee instead of one that holds only on average.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
BANDS = ("low", "watch", "high", "critical")


def weighted_quantile(values: Array, weights: Array, q: float) -> float:
    """Conservative weighted quantile (the finite-sample conformal correction included)."""
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[order]
    cumulative = np.cumsum(w) / w.sum()
    n = len(values)
    level = min(1.0, q * (n + 1) / n) if q > 0.5 else max(0.0, (q * (n + 1) - 1) / n)  # noqa: PLR2004
    index = int(np.searchsorted(cumulative, level, side="left"))
    return float(v[min(index, n - 1)])


@dataclass
class ConformalBands:
    alpha: float = 0.10
    min_events: int = 30  # groups with fewer failures in calibration use pooled thresholds
    critical_rate: float = 0.025
    thresholds: dict[str, tuple[float, float, float]] = field(default_factory=dict)

    def _fit_group(self, p: Array, y: Array, w: Array) -> tuple[float, float, float]:
        failed, survived = y == 1, y == 0
        watch = weighted_quantile(p[failed], w[failed], self.alpha)
        high = max(weighted_quantile(p[survived], w[survived], 1 - self.alpha), watch)
        critical = max(weighted_quantile(p[survived], w[survived], 1 - self.critical_rate), high)
        return watch, high, critical

    def fit(self, p: Array, y: Array, w: Array, groups: NDArray[np.object_]) -> ConformalBands:
        self.thresholds = {"__all__": self._fit_group(p, y, w)}
        for g in np.unique(groups):
            mask = groups == g
            if int(y[mask].sum()) >= self.min_events:
                self.thresholds[str(g)] = self._fit_group(p[mask], y[mask], w[mask])
        return self

    def band(self, p: Array, groups: NDArray[np.object_]) -> NDArray[np.object_]:
        out = np.empty(len(p), dtype=object)
        for i, (pi, g) in enumerate(zip(p, groups, strict=True)):
            watch, high, critical = self.thresholds.get(str(g), self.thresholds["__all__"])
            if pi < watch:
                out[i] = "low"
            elif pi < high:
                out[i] = "watch"
            elif pi < critical:
                out[i] = "high"
            else:
                out[i] = "critical"
        return out

    def coverage(
        self, p: Array, y: Array, w: Array, groups: NDArray[np.object_]
    ) -> dict[str, float]:
        """Weighted share of failures banded watch-or-worse; share of survivors banded high+."""
        bands = self.band(p, groups)
        flagged = bands != "low"
        severe = np.isin(bands, ("high", "critical"))
        failed, survived = y == 1, y == 0
        return {
            "failure_coverage": float(np.average(flagged[failed], weights=w[failed])),
            "survivor_high_rate": float(np.average(severe[survived], weights=w[survived])),
        }
