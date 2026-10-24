"""Turn scores into probabilities that mean what they say (weighted isotonic regression).

A model trained on an enriched sample ranks companies well but its raw outputs are far too
high for the real population (~0.5% insolvency a year). Isotonic regression on the
validation landmark, weighted to the population, maps scores to real-world frequencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from sklearn.isotonic import IsotonicRegression

Array = NDArray[np.float64]


@dataclass
class Calibrator:
    model: IsotonicRegression = field(
        default_factory=lambda: IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    )

    def fit(self, score: Array, y: Array, w: Array) -> Calibrator:
        self.model.fit(score, y, sample_weight=w)
        return self

    def predict(self, score: Array) -> Array:
        return np.asarray(self.model.predict(score), dtype=float)
