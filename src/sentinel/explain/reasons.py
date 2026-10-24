"""Reason codes: which facts pushed this company's risk up or down, in plain English.

Contributions come from the champion model itself, in log-odds: SHAP values for LightGBM,
term contributions for the EBM (it is additive by construction), coefficient × value for
logistic models. Each feature has a sentence template filled with the company's raw values,
so a credit committee reads "Accounts filed 94 days after the deadline", not "f17 = 0.83".
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

Template = Callable[[Any], str | None]


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1e6:  # noqa: PLR2004
        return f"{sign}£{v / 1e6:.1f}m"
    if v >= 1e3:  # noqa: PLR2004
        return f"{sign}£{v / 1e3:.0f}k"
    return f"{sign}£{v:.0f}"


def _days(text: str) -> Template:
    return lambda v: text.format(days=round(v)) if v and v > 0 else None


def _flag(text: str) -> Template:
    return lambda v: text if v else None


def _count(singular: str, plural: str) -> Template:
    return lambda v: (singular if int(v) == 1 else plural.format(n=int(v))) if v and v > 0 else None


REASONS: dict[str, Template] = {
    "accounts_overdue_days": _days("Accounts overdue by {days} days"),
    "accounts_overdue": _flag("Accounts are overdue at Companies House"),
    "confirmation_overdue_days": _days("Confirmation statement overdue by {days} days"),
    "last_days_late": _days("Last accounts filed {days} days after the deadline"),
    "late_filings_3y": _count(
        "Filed accounts late once in the last 3 years",
        "Filed accounts late {n} times in the last 3 years",
    ),
    "irregular_period": _flag("Changed its accounting year-end (a non-12-month period)"),
    "year_end_changed": _flag("Moved its accounting reference date since the last snapshot"),
    "strike_off_proposed": _flag("Companies House has proposed striking it off"),
    "petitions_12m": _count(
        "A winding-up petition in the last 12 months",
        "{n} winding-up petitions in the last 12 months",
    ),
    "petitions_ever": _count(
        "A winding-up petition on record", "{n} winding-up petitions on record"
    ),
    "negative_net_worth": _flag("Liabilities exceed assets (negative net worth)"),
    "turned_negative": _flag("Net worth turned negative in the latest year"),
    "net_worth_to_assets": lambda v: (
        f"Net worth is {v:.0%} of total assets" if v is not None else None
    ),
    "current_ratio": lambda v: (
        f"Current assets cover {v:.2f}× short-term creditors" if v is not None else None
    ),
    "cash_to_assets": lambda v: f"Cash is {v:.0%} of total assets" if v is not None else None,
    "short_debt_to_assets": lambda v: (
        f"Short-term creditors are {v:.0%} of total assets" if v is not None else None
    ),
    "cash_change_pct": lambda v: (
        f"Cash changed {v:+.0%} on the prior year" if v is not None else None
    ),
    "net_worth_change_pct": lambda v: (
        f"Net worth changed {v:+.0%} on the prior year" if v is not None else None
    ),
    "log_total_assets": lambda v: (
        f"Total assets of about {_money(10**v - 1)}" if v is not None else None
    ),
    "charges_outstanding": _count(
        "A charge (secured loan) outstanding", "{n} charges (secured loans) outstanding"
    ),
    "charges_added": _count(
        "A new charge registered since the last snapshot",
        "{n} new charges registered since the last snapshot",
    ),
    "office_moved": _flag("Registered office moved since the last snapshot"),
    "name_changed_12m": _flag("Changed its name in the last 12 months"),
    "age_years": lambda v: f"Company is {v:.1f} years old" if v is not None else None,
    "has_electronic_accounts": lambda v: (
        None if v else "No electronically filed accounts on record"
    ),
    "has_financials": lambda v: None if v else "No machine-readable balance sheet available",
    "never_filed_accounts": _flag("Has never filed accounts"),
    "days_since_last_filing": _days("{days} days since its last accounts filing"),
}


@dataclass(frozen=True)
class Reason:
    feature: str
    text: str
    contribution: float  # log-odds; > 0 raises risk


def contributions(bundle: dict[str, Any], x: pd.DataFrame) -> np.ndarray:
    """Per-feature log-odds contributions for each row of ``x`` (rows × features)."""
    model = bundle["model"]
    name = bundle["champion"]
    if name == "M3_lightgbm":
        values = model.model.predict(x, pred_contrib=True)  # LightGBM's built-in TreeSHAP
        return np.asarray(values, dtype=float)[:, :-1]  # last column is the bias
    if name == "M2_ebm":
        terms = model.model.eval_terms(x)
        names = model.model.term_names_
        out = np.zeros((len(x), x.shape[1]))
        for j, term in enumerate(names):  # pairwise terms are split equally between both
            parts = [p.strip() for p in term.split(" & ")]
            for part in parts:
                out[:, list(x.columns).index(part)] += terms[:, j] / len(parts)
        return out
    if name in ("M1_logistic", "B1_taffler_style"):
        matrix = model.scaler.transform(model._matrix(x))
        design = model.design
        coef = model.model.coef_[0]
        out = np.zeros((len(x), x.shape[1]))
        for j, column in enumerate(design):
            base = next((c for c in x.columns if column == c or column.startswith(f"{c}_")), None)
            if base is not None:
                out[:, list(x.columns).index(base)] += matrix[:, j] * coef[j]
        return out
    return np.zeros((len(x), x.shape[1]))


def reasons(
    row_contributions: np.ndarray, columns: list[str], raw: dict[str, Any], top: int = 5
) -> tuple[list[Reason], list[Reason]]:
    """Top risk drivers and mitigants that have a readable sentence for this company."""
    drivers: list[Reason] = []
    mitigants: list[Reason] = []
    for j in np.argsort(-np.abs(row_contributions)):
        feature, value = columns[j], float(row_contributions[j])
        template = REASONS.get(feature)
        if template is None or abs(value) < 1e-6:  # noqa: PLR2004
            continue
        text = template(raw.get(feature))
        if not text:
            continue
        (drivers if value > 0 else mitigants).append(Reason(feature, text, round(value, 4)))
    return drivers[:top], mitigants[:top]
