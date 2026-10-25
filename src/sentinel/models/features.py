"""The feature catalogue (grouped for ablations) and model-ready matrices.

Groups matter for the ablation the plan asks for: does filing behaviour beat the numbers in
the accounts for small firms? Each group can be switched off to find out.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import polars as pl

# Bump when the bundle's contents or the feature set change shape, so an old bundle is
# never served against new feature code (it is replaced at the next training run).
BUNDLE_VERSION = 2

GROUPS: dict[str, list[str]] = {
    "register": [
        "age_years",
        "accounts_overdue",
        "accounts_overdue_days",
        "confirmation_overdue",
        "confirmation_overdue_days",
        "days_since_accounts_made_up",
        "never_filed_accounts",
        "charges_total",
        "charges_outstanding",
        "charges_satisfied",
        "charges_added",
        "strike_off_proposed",
        "name_changed_12m",
        "office_moved",
        "year_end_changed",
        "accounts_category",
        "sic_section",
        "postcode_area",
    ],
    "filing": [
        "has_electronic_accounts",
        "last_lag_days",
        "last_filing_late",
        "last_days_late",
        "last_doc_bytes",
        "last_is_ixbrl",
        "mean_lag_days_last3",
        "last_period_days",
        "irregular_period",
        "filings_3y",
        "late_filings_3y",
        "max_lag_days_3y",
        "days_since_last_filing",
    ],
    "gazette": [
        "petitions_ever",
        "petitions_12m",
        "petitions_dismissed_12m",
        "days_since_petition",
    ],
    "financial": [
        "has_financials",
        "log_total_assets",
        "current_ratio",
        "cash_ratio",
        "short_debt_to_assets",
        "net_worth_to_assets",
        "working_capital_to_assets",
        "retained_earnings_to_assets",
        "cash_to_assets",
        "negative_net_worth",
        "turned_negative",
        "net_worth_change_pct",
        "cash_change_pct",
        "short_debt_change_pct",
        "asset_growth",
        "reports_turnover",
        "employees",
        "fields_reported",
    ],
    "macro": ["bank_rate", "bank_rate_change_12m"],
}
CATEGORICAL = ("accounts_category", "sic_section", "postcode_area")
# ratios explode when a denominator is tiny; clip to percentiles learned on training data
CLIPPED = (
    "current_ratio",
    "cash_ratio",
    "short_debt_to_assets",
    "net_worth_to_assets",
    "working_capital_to_assets",
    "retained_earnings_to_assets",
    "cash_to_assets",
    "net_worth_change_pct",
    "cash_change_pct",
    "short_debt_change_pct",
    "asset_growth",
)
CLIP_QUANTILES = (0.01, 0.99)


def feature_names(
    groups: tuple[str, ...] = ("register", "filing", "gazette", "financial"),
) -> list[str]:
    return [name for group in groups for name in GROUPS[group]]


@dataclass
class Preprocessor:
    """Learns clip bounds and category levels on training rows; applies them anywhere."""

    features: list[str]
    bounds: dict[str, tuple[float, float]] = field(default_factory=dict)
    levels: dict[str, list[str]] = field(default_factory=dict)

    def fit(self, frame: pl.DataFrame) -> Preprocessor:
        for name in self.features:
            if name in CLIPPED:
                values = frame[name].drop_nulls().to_numpy()
                if values.size:
                    low, high = np.quantile(values, CLIP_QUANTILES)
                    self.bounds[name] = (float(low), float(high))
            if name in CATEGORICAL:
                counts = (
                    frame[name].fill_null("unknown").value_counts().sort("count", descending=True)
                )
                self.levels[name] = counts[name].to_list()
        return self

    def transform(self, frame: pl.DataFrame) -> pd.DataFrame:
        """A pandas frame: numbers as float (NaN = missing), categoricals as pandas categories."""
        columns: dict[str, object] = {}
        for name in self.features:
            series = frame[name]
            if name in CATEGORICAL:
                values = series.fill_null("unknown").to_list()
                columns[name] = pd.Categorical(values, categories=self.levels[name])
                continue
            numeric = series.cast(pl.Float64).to_numpy()
            if name in self.bounds:
                low, high = self.bounds[name]
                numeric = np.clip(numeric, low, high)
            columns[name] = numeric
        return pd.DataFrame(columns)


def matrix_for_linear(
    features: pd.DataFrame, medians: dict[str, float] | None = None
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Linear models need no NaNs: median-impute numbers, add missing flags, one-hot categories."""
    categorical = [
        str(c) for c in features.columns if isinstance(features[c].dtype, pd.CategoricalDtype)
    ]
    numeric_cols = [str(c) for c in features.columns if str(c) not in categorical]
    numeric = features[numeric_cols]
    if medians is None:
        medians = {
            c: float(np.nanmedian(numeric[c])) if numeric[c].notna().any() else 0.0
            for c in numeric_cols
        }
    filled = numeric.fillna(medians)
    flags = pd.DataFrame(
        {f"{c}_missing": numeric[c].isna().astype(float) for c in numeric_cols if c in medians},
        index=features.index,
    )
    dummies = (
        pd.get_dummies(features[categorical], dtype=float)
        if categorical
        else pd.DataFrame(index=features.index)  # get_dummies rejects an empty selection
    )
    return pd.concat([filled, flags, dummies], axis=1), medians
