"""iXBRL / XBRL accounts → facts → ~20 canonical fields for this year and last year.

UK accounts are web pages with machine-readable numbers tagged inside them (inline XBRL).
A tag says *which* concept a number is ("Creditors"), *for which date* (its context) and
*with which qualifiers* (dimensions such as "due within one year").

What makes it messy, and how this module copes:
- two inline-XBRL versions (2008, 2013) and two taxonomies (old UK GAAP, FRS 102), with
  arbitrary prefixes (``core:``, ``ns5:``…) → match on *local* names, ignore namespaces;
- the same idea under different names (``CashBankInHand`` vs ``CashBankOnHand``) → aliases;
- "creditors due within one year" is either its own concept or ``Creditors`` + a dimension;
- display formats (``1,234``, ``1.234,56``, ``-`` for zero), ``scale`` (thousands) and
  ``sign="-"`` → one number parser, property-tested.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from lxml import etree

PRIOR_MIN_DAYS = 300  # a comparative balance sheet is ~1 year before the current one
PRIOR_MAX_DAYS = 430
CURRENT_SLACK_DAYS = 7
ZERO_FORMATS = ("zerodash", "fixed-zero", "fixedzero")


@dataclass(frozen=True)
class Fact:
    concept: str  # local name, e.g. "Creditors"
    value: float
    end: date  # instant, or end of a duration
    start: date | None  # None for instants
    dims: frozenset[tuple[str, str]]  # {(dimension local name, member local name)}


# ------------------------------------------------------------------ numbers
_NOT_NUMBER = re.compile(r"[^0-9.,\-]")


DASHES = frozenset({"-", "\u2013", "\u2014"})


def parse_number(text: str, fmt: str | None = None) -> float | None:
    """Parse a displayed number using its iXBRL format; None if it is not a number.

    The displayed text never carries the sign (that is the ``sign`` attribute's job), so
    only digits and separators matter. A dash, or a "zero" format, means 0.
    """
    fmt_local = (fmt or "").split(":")[-1].lower().replace("-", "")
    raw = text.strip()
    if raw in DASHES or fmt_local in {f.replace("-", "") for f in ZERO_FORMATS}:
        return 0.0
    cleaned = _NOT_NUMBER.sub("", raw).replace("-", "")
    if not any(c.isdigit() for c in cleaned):
        return None
    if "commadecimal" in fmt_local or "numdotcomma" in fmt_local:  # 1.234,56
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "numspacecomma" in fmt_local:
        cleaned = cleaned.replace(",", ".")
    else:  # 1,234.56 (UK default)
        cleaned = cleaned.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


# ------------------------------------------------------------------ documents
def _local(qname: str | None) -> str:
    return (qname or "").split(":")[-1].split("}")[-1]


def _date(text: str | None) -> date | None:
    try:
        return date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return None


def _contexts(root: Any) -> dict[str, tuple[date, date | None, frozenset[tuple[str, str]]]]:
    contexts = {}
    for ctx in root.iter():
        if not isinstance(ctx.tag, str) or _local(ctx.tag) != "context":
            continue
        instant = end = start = None
        dims = []
        for el in ctx.iter():
            if not isinstance(el.tag, str):
                continue
            tag = _local(el.tag)
            if tag == "instant":
                instant = _date(el.text)
            elif tag == "endDate":
                end = _date(el.text)
            elif tag == "startDate":
                start = _date(el.text)
            elif tag in {"explicitMember", "typedMember"}:
                dims.append((_local(el.get("dimension")), _local((el.text or "").strip())))
        period_end = instant or end
        if period_end is not None and ctx.get("id"):
            contexts[ctx.get("id")] = (period_end, None if instant else start, frozenset(dims))
    return contexts


def parse_document(content: bytes) -> list[Fact]:
    """Every numeric fact in an iXBRL (HTML) or plain XBRL (XML) accounts document."""
    parser = etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False, no_network=True)
    root = etree.fromstring(content, parser)
    if root is None:
        return []
    contexts = _contexts(root)
    facts = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = _local(el.tag)
        context = el.get("contextRef")
        if context is None or context not in contexts:
            continue
        if tag == "nonFraction":  # inline XBRL
            concept = _local(el.get("name"))
            nil = el.get("{http://www.w3.org/2001/XMLSchema-instance}nil") == "true"
            text = "".join(str(t) for t in el.itertext())
            value = None if nil else parse_number(text, el.get("format"))
            if value is not None:
                value *= 10 ** int(el.get("scale") or 0)
                if el.get("sign") == "-":
                    value = -value
        elif el.get("unitRef") is not None:  # plain XBRL: the element *is* the concept
            concept = tag
            value = parse_number(el.text or "")
            if value is not None and (el.text or "").strip().startswith("-"):
                value = -value
        else:
            continue
        if value is None:
            continue
        end, start, dims = contexts[context]
        facts.append(Fact(concept, value, end, start, dims))
    return facts


# ------------------------------------------------------------------ canonical fields
WITHIN_ONE_YEAR = {"WithinOneYear", "CurrentFinancialInstruments"}
AFTER_ONE_YEAR = {"AfterOneYear", "NonCurrentFinancialInstruments", "BetweenOneFiveYears"}
IGNORABLE_DIMS = {"CurrenciesDimension", "CountriesRegionsDimension"}


@dataclass(frozen=True)
class Rule:
    concepts: tuple[str, ...]
    members: frozenset[str] = frozenset()  # required dimension member(s); empty = none
    flow: bool = False  # a period amount (turnover) rather than a balance (cash)


RULES: dict[str, tuple[Rule, ...]] = {
    "cash": (Rule(("CashBankOnHand", "CashBankInHand", "CashAtBankAndInHand")),),
    "debtors": (Rule(("Debtors",)),),
    "trade_debtors": (Rule(("TradeDebtorsTradeReceivables", "TradeDebtors")),),
    "inventories": (Rule(("TotalInventories", "Stocks", "StocksInventory")),),
    "current_assets": (Rule(("CurrentAssets",)),),
    "fixed_assets": (
        Rule(("FixedAssets", "TotalFixedAssets")),
        Rule(("PropertyPlantEquipment", "TangibleFixedAssets")),
    ),
    "creditors_within_1y": (
        Rule(("Creditors",), frozenset(WITHIN_ONE_YEAR)),
        Rule(("CreditorsDueWithinOneYear", "CreditorsAmountsFallingDueWithinOneYear")),
    ),
    "creditors_after_1y": (
        Rule(("Creditors",), frozenset(AFTER_ONE_YEAR)),
        Rule(("CreditorsDueAfterOneYear", "CreditorsAmountsFallingDueAfterMoreThanOneYear")),
    ),
    "trade_creditors": (Rule(("TradeCreditorsTradePayables", "TradeCreditors")),),
    "bank_borrowings": (Rule(("BankBorrowingsOverdrafts", "BankBorrowings", "BankOverdrafts")),),
    "net_current_assets": (Rule(("NetCurrentAssetsLiabilities",)),),
    "total_assets_less_cl": (Rule(("TotalAssetsLessCurrentLiabilities",)),),
    "provisions": (Rule(("ProvisionsForLiabilitiesBalanceSheetSubtotal", "Provisions")),),
    "net_assets": (
        Rule(("NetAssetsLiabilities", "NetAssetsLiabilitiesIncludingPensionAssetLiability")),
    ),
    "equity": (Rule(("Equity", "ShareholderFunds", "TotalEquity")),),
    "retained_earnings": (
        Rule(("Equity",), frozenset({"RetainedEarningsAccumulatedLosses"})),
        Rule(("ProfitLossAccountReserve", "RetainedEarningsAccumulatedLosses")),
    ),
    "share_capital": (
        Rule(("Equity",), frozenset({"ShareCapital"})),
        Rule(("CalledUpShareCapital",)),
    ),
    "turnover": (
        Rule(("TurnoverRevenue", "Turnover", "TurnoverGrossOperatingRevenue"), flow=True),
    ),
    "profit_loss": (
        Rule(
            ("ProfitLoss", "ProfitLossForPeriod", "ProfitLossOnOrdinaryActivitiesAfterTax"),
            flow=True,
        ),
    ),
    "employees": (
        Rule(("AverageNumberEmployeesDuringPeriod", "AverageNumberEmployees"), flow=True),
    ),
}
FIELDS = tuple(RULES)


def _dims_match(fact: Fact, rule: Rule) -> bool:
    relevant = {member for dim, member in fact.dims if dim not in IGNORABLE_DIMS}
    if rule.members:
        return bool(relevant & rule.members) and len(relevant) == 1
    return not relevant


def _pick(values: list[float]) -> float:
    """Most frequent value (the same number is often tagged twice: statement and note)."""
    return Counter(values).most_common(1)[0][0]


def canonical(facts: list[Fact], balance_sheet_date: date) -> dict[str, float | None]:
    """This year's and last year's value of every canonical field (``<field>_prior``)."""
    instants = {f.end for f in facts if f.start is None}
    window = (
        balance_sheet_date - timedelta(days=PRIOR_MAX_DAYS),
        balance_sheet_date - timedelta(days=PRIOR_MIN_DAYS),
    )
    prior = max((d for d in instants if window[0] <= d <= window[1]), default=None)
    # the filename's made-up date and the tagged date occasionally differ by a few days
    near = [f.end for f in facts if abs((f.end - balance_sheet_date).days) <= CURRENT_SLACK_DAYS]
    current_end = max(near, default=None)
    out: dict[str, float | None] = {}
    for field, rules in RULES.items():
        for suffix, end in (("", current_end), ("_prior", prior)):
            value = None
            for rule in rules:
                matches = [
                    f.value
                    for f in facts
                    if f.concept in rule.concepts
                    and f.end == end
                    and (f.start is not None) == rule.flow
                    and _dims_match(f, rule)
                ]
                if matches:
                    value = _pick(matches)
                    break
            out[field + suffix] = value
    return out
