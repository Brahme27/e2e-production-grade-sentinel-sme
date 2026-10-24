"""12-month insolvency classifiers, from a junior analyst's rule to a tuned GBM.

    B0  rules: negative net worth OR accounts overdue
    B1  Taffler / Altman-style logistic regression on five classic ratios
    M1  logistic regression on every feature
    M2  EBM (explainable boosting): glass-box champion candidate
    M3  LightGBM, tuned with Optuna on the validation landmark

Models train on the enriched case–control sample (which acts like class weighting, keeping
calibration sane, unlike SMOTE), then probabilities are calibrated on the validation
landmark with population weights (``calibrate.py``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import lightgbm as lgb
import numpy as np
import pandas as pd
from interpret.glassbox import ExplainableBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from sentinel.models.features import matrix_for_linear
from sentinel.models.metrics import weighted_auc

CLASSIC_RATIOS = (
    "working_capital_to_assets",
    "net_worth_to_assets",
    "short_debt_to_assets",
    "cash_ratio",
    "retained_earnings_to_assets",
    "has_financials",
)


class Scorer(Protocol):
    name: str

    def fit(
        self,
        x: pd.DataFrame,
        y: np.ndarray,
        x_valid: pd.DataFrame,
        y_valid: np.ndarray,
        w_valid: np.ndarray,
    ) -> Scorer: ...

    def score(self, x: pd.DataFrame) -> np.ndarray: ...


@dataclass
class RuleBaseline:
    """What a junior analyst does: flag negative net worth or overdue accounts."""

    name: str = "B0_rules"

    def fit(self, x: pd.DataFrame, y: np.ndarray, *_: Any) -> RuleBaseline:
        return self

    def score(self, x: pd.DataFrame) -> np.ndarray:
        negative = x.get("negative_net_worth", pd.Series(0.0, index=x.index)).fillna(0)
        overdue = x.get("accounts_overdue", pd.Series(0.0, index=x.index)).fillna(0)
        return np.asarray(2 * negative + overdue, dtype=float)  # either flag; both is worst


@dataclass
class LinearModel:
    """Logistic regression with median imputation, missing flags and one-hot categories."""

    name: str
    columns: tuple[str, ...] | None = None  # None = every feature
    c: float = 0.5
    model: Any = None
    scaler: Any = None
    medians: dict[str, float] | None = None
    design: list[str] | None = None

    def _matrix(self, x: pd.DataFrame) -> pd.DataFrame:
        subset = x[list(self.columns)] if self.columns else x
        matrix, self.medians = matrix_for_linear(subset, self.medians)
        if self.design is None:
            self.design = list(matrix.columns)
        return matrix.reindex(columns=self.design, fill_value=0.0)

    def fit(self, x: pd.DataFrame, y: np.ndarray, *_: Any) -> LinearModel:
        matrix = self._matrix(x)
        self.scaler = StandardScaler().fit(matrix)
        self.model = LogisticRegression(C=self.c, max_iter=2000).fit(
            self.scaler.transform(matrix), y
        )
        return self

    def score(self, x: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.model.predict_proba(self.scaler.transform(self._matrix(x)))[:, 1])


@dataclass
class EBM:
    name: str = "M2_ebm"
    interactions: int = 10
    model: Any = None

    def fit(self, x: pd.DataFrame, y: np.ndarray, *_: Any) -> EBM:
        self.model = ExplainableBoostingClassifier(
            interactions=self.interactions,
            outer_bags=4,
            max_rounds=3000,
            n_jobs=4,
            random_state=42,
        ).fit(x, y)
        return self

    def score(self, x: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.model.predict_proba(x)[:, 1])


@dataclass
class LightGBM:
    name: str = "M3_lightgbm"
    trials: int = 30
    params: dict[str, Any] | None = None
    model: Any = None

    def _train(self, params: dict[str, Any], x: pd.DataFrame, y: np.ndarray) -> lgb.LGBMClassifier:
        return lgb.LGBMClassifier(
            objective="binary", n_jobs=4, random_state=42, verbose=-1, **params
        ).fit(x, y)

    def fit(
        self,
        x: pd.DataFrame,
        y: np.ndarray,
        x_valid: pd.DataFrame,
        y_valid: np.ndarray,
        w_valid: np.ndarray,
    ) -> LightGBM:
        if self.params is None:
            import optuna  # noqa: PLC0415 - tuning only; the API image does not ship Optuna

            def objective(trial: optuna.Trial) -> float:
                params = {
                    "n_estimators": trial.suggest_int("n_estimators", 150, 900, step=50),
                    "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.15, log=True),
                    "num_leaves": trial.suggest_int("num_leaves", 15, 127, log=True),
                    "min_child_samples": trial.suggest_int("min_child_samples", 20, 400, log=True),
                    "subsample": trial.suggest_float("subsample", 0.6, 1.0),
                    "subsample_freq": 1,
                    "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
                    "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
                }
                model = self._train(params, x, y)
                return weighted_auc(
                    y_valid, np.asarray(model.predict_proba(x_valid))[:, 1], w_valid
                )

            optuna.logging.set_verbosity(optuna.logging.WARNING)
            study = optuna.create_study(
                direction="maximize", sampler=optuna.samplers.TPESampler(seed=42)
            )
            study.optimize(objective, n_trials=self.trials)
            self.params = study.best_params | {"subsample_freq": 1}
        self.model = self._train(self.params, x, y)
        return self

    def score(self, x: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.model.predict_proba(x)[:, 1])


def ladder(trials: int = 30) -> list[Scorer]:
    return [
        RuleBaseline(),
        LinearModel("B1_taffler_style", columns=CLASSIC_RATIOS),
        LinearModel("M1_logistic"),
        EBM(),
        LightGBM(trials=trials),
    ]
