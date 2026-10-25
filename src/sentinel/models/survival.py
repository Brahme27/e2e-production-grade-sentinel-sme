"""When, not just if: competing-risks survival for insolvency (cause 1) vs exit (cause 2).

A company leaves the risk set in one of two ways: it becomes insolvent (a credit loss) or it
closes down solvently (strike-off, members' liquidation). Treating closures as "survived"
or simply as censoring biases the insolvency curve, because a firm that has closed can no
longer fail. The standard fix is **cause-specific hazards**:

    h1(t|x) = h1,0(t)·exp(x·β1)      hazard of insolvency
    h2(t|x) = h2,0(t)·exp(x·β2)      hazard of a solvent exit
    S(t|x)  = exp(−H1(t|x) − H2(t|x))  probability of still being on the register
    CIF1(t|x) = Σ_{tj ≤ t} h1(tj|x) · S(tj−|x)   cumulative incidence of insolvency

The naive single-risk number 1 − exp(−H1(t|x)) ignores that exits remove firms from risk,
and overstates insolvency; the ablation measures by how much.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from lifelines.exceptions import ConvergenceError
from numpy.typing import NDArray

Array = NDArray[np.float64]
HORIZONS = (182, 365, 548, 730)  # 6, 12, 18 and 24 months, in days
Z_CLIP = 8.0  # standardised values beyond this are clipped (keeps exp(x·β) finite)
MIN_SPREAD = 1e-9


@dataclass
class CauseSpecificCox:
    """Two weighted Cox models sharing a design matrix; predicts CIF curves."""

    penalizer: float = 0.01
    models: dict[int, CoxPHFitter] = field(default_factory=dict)

    def fit(
        self, x: pd.DataFrame, time: Array, cause: NDArray[np.int64], w: Array
    ) -> CauseSpecificCox:
        # weights rescaled to mean 1: lifelines adds the ridge penalty to the *summed*
        # weighted log-likelihood, so this sets the penalty relative to the sample size
        # rather than to raw weights of ~400 (where it would be ~400 times weaker), and it
        # keeps the Newton steps stable
        weights = w / w.mean()
        for k in (1, 2):
            frame = x.assign(_t=np.maximum(time, 1), _e=(cause == k).astype(int), _w=weights)
            self.models[k] = self._fit_one(frame)
        return self

    def _fit_one(self, frame: pd.DataFrame) -> CoxPHFitter:
        """Fit, retrying with smaller Newton steps and more shrinkage if it fails to converge."""
        attempts = ((self.penalizer, 0.95), (max(self.penalizer * 10, 0.1), 0.3))
        for i, (penalizer, step) in enumerate(attempts):
            model = CoxPHFitter(penalizer=penalizer)
            try:
                return model.fit(
                    frame,
                    duration_col="_t",
                    event_col="_e",
                    weights_col="_w",
                    robust=False,
                    fit_options={"step_size": step},
                )
            except ConvergenceError:
                if i == len(attempts) - 1:
                    raise
        raise AssertionError("unreachable")  # pragma: no cover

    def _cumulative_hazards(self, x: pd.DataFrame) -> tuple[Array, Array, Array]:
        """Event times and each cause's cumulative hazard at those times, per company."""
        grid = np.union1d(
            self.models[1].baseline_cumulative_hazard_.index.to_numpy(),
            self.models[2].baseline_cumulative_hazard_.index.to_numpy(),
        )
        hazards = []
        for k in (1, 2):
            base = self.models[k].baseline_cumulative_hazard_
            on_grid = np.interp(grid, base.index.to_numpy(), base.iloc[:, 0].to_numpy(), left=0.0)
            partial = np.asarray(self.models[k].predict_partial_hazard(x), dtype=float)
            hazards.append(np.outer(partial, on_grid))
        return grid, hazards[0], hazards[1]

    def cif(self, x: pd.DataFrame, horizons: tuple[int, ...] = HORIZONS) -> Array:
        """Cumulative incidence of insolvency at each horizon (rows = companies)."""
        grid, h1, h2 = self._cumulative_hazards(x)
        survival_before = np.exp(-(h1 + h2))
        survival_before = np.hstack([np.ones((len(x), 1)), survival_before[:, :-1]])
        increments = np.diff(np.hstack([np.zeros((len(x), 1)), h1]), axis=1)
        cumulative = np.cumsum(increments * survival_before, axis=1)
        return np.column_stack([_at(grid, cumulative, h) for h in horizons])

    def single_risk(self, x: pd.DataFrame, horizons: tuple[int, ...] = HORIZONS) -> Array:
        """The naive answer that ignores exits: 1 − exp(−H1)."""
        grid, h1, _ = self._cumulative_hazards(x)
        return np.column_stack([_at(grid, 1 - np.exp(-h1), h) for h in horizons])

    def hazard_ratios(self, cause: int = 1) -> pd.DataFrame:
        summary: pd.DataFrame = self.models[cause].summary
        return summary[["exp(coef)", "p"]].sort_values("exp(coef)", ascending=False)


def _at(grid: Array, curves: Array, horizon: int) -> Array:
    """Value of each curve at ``horizon`` (step function: last grid point ≤ horizon)."""
    index = int(np.searchsorted(grid, horizon, side="right")) - 1
    return curves[:, index] if index >= 0 else np.zeros(curves.shape[0])


@dataclass
class BoostedSurvival:
    """Non-linear, cause-specific (insolvency) survival: gradient-boosted Cox loss.

    Trained on the enriched sample WITHOUT population weights, like the classifiers: with
    weights of ~400 per control, scikit-survival's boosted Cox ranked worse than chance on
    our data (test AUC 0.47 vs 0.77 unweighted). It only ranks, so it is judged on weighted
    time-dependent AUC; the calibrated curves come from ``CauseSpecificCox``. Its Cox loss
    costs O(n²) per tree, so it trains on a subsample (``train.BOOSTED_SURVIVAL_ROWS``).
    """

    n_estimators: int = 300
    learning_rate: float = 0.05
    max_depth: int = 3
    model: Any = None

    def fit(
        self, x: pd.DataFrame, time: Array, cause: NDArray[np.int64], w: Array
    ) -> BoostedSurvival:
        y = np.array(
            list(zip(cause == 1, np.maximum(time, 1).astype(float), strict=True)),
            dtype=[("event", bool), ("time", float)],
        )
        from sksurv.ensemble import GradientBoostingSurvivalAnalysis  # noqa: PLC0415 - training only

        self.model = GradientBoostingSurvivalAnalysis(
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            max_depth=self.max_depth,
            subsample=0.8,
            random_state=42,
        ).fit(x.to_numpy(dtype=float), y)  # w deliberately unused: see the docstring
        return self

    def risk(self, x: pd.DataFrame) -> Array:
        return np.asarray(self.model.predict(x.to_numpy(dtype=float)), dtype=float)


def aalen_johansen(
    time: Array, cause: NDArray[np.int64], w: Array, horizons: tuple[int, ...] = HORIZONS
) -> Array:
    """Weighted non-parametric cumulative incidence of cause 1 (the observed truth)."""
    order = np.argsort(time, kind="stable")
    t, c, wt = time[order], cause[order], w[order]
    at_risk = wt.sum()
    survival, incidence = 1.0, 0.0
    out, h_index = [], 0
    unique_times = np.unique(t)
    position = 0
    for u in unique_times:
        while h_index < len(horizons) and horizons[h_index] < u:
            out.append(incidence)
            h_index += 1
        same = slice(position, position + int(np.sum(t == u)))
        d1 = wt[same][c[same] == 1].sum()
        d_all = wt[same][c[same] != 0].sum()
        incidence += survival * d1 / at_risk
        survival *= 1 - d_all / at_risk
        at_risk -= wt[same].sum()
        position = same.stop
        if at_risk <= 0:
            break
    while h_index < len(horizons):
        out.append(incidence)
        h_index += 1
    return np.asarray(out, dtype=float)


def survival_design(
    features: pd.DataFrame, numeric: list[str], stats: dict[str, Any] | None = None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """A dense, standardised matrix for Cox: training medians fill gaps, then each column is
    centred and scaled by its training spread (clipped at ±Z_CLIP). Columns with no spread
    in training (e.g. a source not yet harvested) are dropped: they carry no information and
    make the Newton steps singular. ``stats`` from training are reused at scoring time."""
    frame = features[numeric].astype(float)
    if stats is None:
        medians = {
            c: float(np.nanmedian(frame[c])) if frame[c].notna().any() else 0.0 for c in numeric
        }
        filled = frame.fillna(medians)
        means = {c: float(filled[c].mean()) for c in numeric}
        scales = {c: float(filled[c].std(ddof=0)) for c in numeric}
        kept = [c for c in numeric if scales[c] > MIN_SPREAD]
        stats = {"median": medians, "mean": means, "scale": scales, "columns": kept}
    kept = list(stats["columns"])
    filled = frame.fillna(stats["median"])[kept]
    z = (filled - pd.Series(stats["mean"])[kept]) / pd.Series(stats["scale"])[kept]
    return z.clip(-Z_CLIP, Z_CLIP), stats
