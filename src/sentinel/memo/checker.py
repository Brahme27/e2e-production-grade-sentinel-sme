"""Numeric faithfulness: every number in a memo must come from the fact sheet.

An LLM summarising a credit file can turn £1.2m into £12m, round 8.3% to 83%, or invent a
date. This checker is deliberately *not* another LLM: it extracts every money amount,
percentage, multiple, count, year and date from the memo with regular expressions and
matches each against the fact sheet, by type, within the precision the memo displayed.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Any

MONEY = re.compile(r"(-?)£\s?(-?\d[\d,]*(?:\.\d+)?)\s*(bn|m|k|million|thousand|billion)?\b", re.I)
PERCENT = re.compile(r"(-?\d+(?:\.\d+)?)\s?%")
# "0.75×", "0.75x" or "0.75 times" (the × form must not run into a word: "3x3", "4xl")
MULTIPLE = re.compile(r"(\d+(?:\.\d+)?)\s?(?:[×x](?![A-Za-z0-9])|times\b)")
ISO_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
# full or abbreviated month names ("31 March 2025", "31 Mar 2025", "Sept. 2025")
MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
    r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
)
LONG_DATE = re.compile(rf"\b(\d{{1,2}}\s+{MONTH}\s+\d{{4}})\b")
MONTH_YEAR = re.compile(rf"\b({MONTH}\s+\d{{4}})\b")
YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
PLAIN = re.compile(r"(?<![\w.£%-])(\d+(?:\.\d+)?)(?![\w%×.])")
SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}
SENTENCE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Mention:
    kind: str  # money | percent | multiple | date | year | count
    text: str
    value: float  # money in £, percent in points, dates as ordinal
    tolerance: float


@dataclass
class Facts:
    """Fact-sheet numbers grouped by the kind of mention that may cite them."""

    money: set[float] = field(default_factory=set)
    percent: set[float] = field(default_factory=set)
    multiple: set[float] = field(default_factory=set)
    count: set[float] = field(default_factory=set)
    dates: set[int] = field(default_factory=set)
    years: set[int] = field(default_factory=set)


def _precision(number: str) -> float:
    """Half a unit of the last displayed digit: '1.2' → 0.05, '94' → 0.5."""
    decimals = len(number.split(".")[1]) if "." in number else 0
    return float(0.5 * 10**-decimals)


def _parse_date(text: str) -> date | None:
    text = re.sub(r"\bSept\b", "Sep", text.replace(".", ""))
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %Y", "%b %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _money(m: re.Match[str]) -> Mention:
    raw = m.group(2).replace(",", "")
    scale = SCALE.get((m.group(3) or "").lower(), 1.0)
    sign = -1.0 if (m.group(1) or raw.startswith("-")) else 1.0
    value = sign * abs(float(raw)) * scale
    return Mention("money", m.group(0), value, _precision(raw) * scale + 0.01 * abs(value))


def _date_mention(tolerance: float) -> Callable[[re.Match[str]], Mention | None]:
    def build(m: re.Match[str]) -> Mention | None:
        parsed = _parse_date(m.group(1))
        return Mention("date", m.group(0), float(parsed.toordinal()), tolerance) if parsed else None

    return build


def _numeric(kind: str, slack: float) -> Callable[[re.Match[str]], Mention]:
    return lambda m: Mention(kind, m.group(0), float(m.group(1)), _precision(m.group(1)) + slack)


# order matters: the first pattern to claim a stretch of text wins ("£1.2m" is money, not 1.2)
PATTERNS: tuple[tuple[re.Pattern[str], Callable[[re.Match[str]], Mention | None]], ...] = (
    (MONEY, _money),
    (ISO_DATE, _date_mention(0.0)),
    (LONG_DATE, _date_mention(0.0)),
    (MONTH_YEAR, _date_mention(31.0)),
    (PERCENT, _numeric("percent", 0.01)),
    (MULTIPLE, _numeric("multiple", 0.01)),
    (YEAR, lambda m: Mention("year", m.group(0), float(m.group(1)), 0.0)),
    (PLAIN, _numeric("count", 0.0)),
)


# LLMs write typographic spaces and dashes ("£4.0\u202fm", "\u22128%"); read them as ASCII
TYPOGRAPHY = str.maketrans(
    {"\u202f": " ", "\u00a0": " ", "\u2009": " ", "\u2007": " ", "\u2212": "-", "\u2011": "-"}
)


def extract(text: str) -> list[Mention]:
    """Every checkable number in ``text`` (each character is claimed by one pattern only)."""
    text = text.translate(TYPOGRAPHY)
    mentions: list[Mention] = []
    taken: list[tuple[int, int]] = []
    for pattern, build in PATTERNS:
        for m in pattern.finditer(text):
            start_, end_ = m.span()
            if any(start_ < e and s_ < end_ for s_, e in taken):
                continue
            mention = build(m)
            if mention is not None:
                taken.append((start_, end_))
                mentions.append(mention)
    return mentions


def collect_facts(sheet: dict[str, Any]) -> Facts:
    """Walk the fact sheet; its own sentences (reason texts) are parsed with ``extract`` too."""
    facts = Facts()

    def walk(path: str, value: Any) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                for number in re.findall(r"\d+", str(k)):  # horizons in keys: "18m" → 18
                    facts.count.add(float(number))
                walk(f"{path}.{k}", v)
        elif isinstance(value, list | tuple):
            for v in value:
                walk(path, v)
        elif isinstance(value, bool) or value is None:
            return
        elif isinstance(value, int | float):
            add_number(path, float(value))
        elif isinstance(value, date):
            facts.dates.add(value.toordinal())
            facts.years.add(value.year)
        elif isinstance(value, str):
            if (parsed := _parse_date(value)) is not None:
                facts.dates.add(parsed.toordinal())
                facts.years.add(parsed.year)
            for mention in extract(value):
                add_mention(mention)

    def add_number(path: str, value: float) -> None:
        segments = [segment.lower() for segment in path.split(".") if segment]
        is_share = any(
            seg.startswith(PERCENT_KEYS) or seg.endswith(PERCENT_SUFFIXES) for seg in segments
        )
        if is_share:
            facts.percent.add(value * 100)
        if any("ratio" in seg or "multiple" in seg for seg in segments):
            facts.multiple.add(value)
        facts.money.add(abs(value))  # wording carries the sign: "net liabilities of £1.2m"
        facts.count.add(value)

    def add_mention(mention: Mention) -> None:
        bucket = {
            "money": facts.money,
            "percent": facts.percent,
            "multiple": facts.multiple,
            "count": facts.count,
        }
        if mention.kind == "multiple" and mention.text.endswith("times"):
            facts.count.add(mention.value)  # "late 3 times" in the facts is a count
        elif mention.kind in bucket:
            bucket[mention.kind].add(mention.value)
        elif mention.kind == "date":
            facts.dates.add(int(mention.value))
        elif mention.kind == "year":
            facts.years.add(int(mention.value))

    walk("", sheet)
    return facts


PERCENT_KEYS = ("pd", "cif", "share", "rate", "probability")
PERCENT_SUFFIXES = ("_pct", "_to_assets", "_change")


def _matches(mention: Mention, candidates: Iterable[float]) -> bool:
    return any(abs(mention.value - c) <= mention.tolerance + 1e-9 for c in candidates)


def supported(mention: Mention, facts: Facts) -> bool:
    if mention.kind == "money":  # magnitudes only: the sign lives in the wording
        return _matches(replace(mention, value=abs(mention.value)), facts.money)
    if mention.kind == "percent":  # "down 8%" cites "changed -8%": compare magnitudes
        return _matches(replace(mention, value=abs(mention.value)), (abs(v) for v in facts.percent))
    if mention.kind == "multiple":
        # "late 3 times" may restate a count; "12×" must be a ratio in the facts
        wording_is_times = mention.text.endswith("times")
        return _matches(
            mention, facts.multiple | facts.count if wording_is_times else facts.multiple
        )
    if mention.kind == "date":
        return _matches(mention, (float(d) for d in facts.dates))
    if mention.kind == "year":
        return int(mention.value) in facts.years
    # small counts ("two years", "3 times") are checked against counts in the facts
    return _matches(mention, facts.count)


@dataclass
class Verification:
    numbers: int
    verified: int
    unverified: list[str]
    flagged_sentences: list[str]

    @property
    def ok(self) -> bool:
        return not self.unverified

    @property
    def rate(self) -> float:
        return 1.0 if self.numbers == 0 else self.verified / self.numbers


def verify(texts: Iterable[str], sheet: dict[str, Any]) -> Verification:
    facts = collect_facts(sheet)
    total, good, bad, flagged = 0, 0, [], []
    for text in texts:
        for sentence in SENTENCE.split(text):
            problems = [m.text for m in extract(sentence) if not supported(m, facts)]
            total += len(extract(sentence))
            good += len(extract(sentence)) - len(problems)
            if problems:
                bad.extend(problems)
                flagged.append(sentence)
    return Verification(total, good, bad, flagged)
