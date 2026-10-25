"""Credit memo: numeric faithfulness checker and the generate-check-retry loop."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from sentinel.llm.client import LLMClient, LLMResponse, LLMUnavailableError
from sentinel.memo.checker import collect_facts, extract, verify
from sentinel.memo.generate import MAX_ATTEMPTS, generate_memo

SHEET: dict[str, Any] = {
    "as_of": "2025-03-01",
    "company": {"number": "01234567", "name": "ACME WIDGETS LTD", "age_years": 12.4},
    "risk": {"pd_12m": 0.0834, "band": "high", "cif": {"6m": 0.041, "12m": 0.0834, "18m": 0.112}},
    "financials": {
        "year_end": "2023-12-31",
        "net_worth": -1_234_000.0,
        "net_worth_prior": 250_000.0,
        "cash": 45_000.0,
        "current_ratio": 0.75,
    },
    "drivers": [
        "Last accounts filed 94 days after the deadline",
        "Filed accounts late 3 times in the last 3 years",
    ],
    "mitigants": ["Company is 12.4 years old"],
}


def test_extraction_by_kind() -> None:
    kinds = [
        (m.kind, m.text)
        for m in extract(
            "Net liabilities of £1.2m, PD 8.3%, ratio 0.75×, 94 days, 31 December 2023."
        )
    ]
    assert kinds == [
        ("money", "£1.2m"),
        ("date", "31 December 2023"),
        ("percent", "8.3%"),
        ("multiple", "0.75×"),
        ("count", "94"),
    ]


def test_faithful_memo_passes_and_slips_are_caught() -> None:
    good = verify(
        [
            "Net liabilities of £1.2m at 31 December 2023, against net assets of £250k a year earlier.",
            "The 12-month PD is 8.3%, rising to 11.2% at 18 months; cash was £45k and the current ratio 0.75×.",
            "Accounts were filed 94 days late; it filed late 3 times in 3 years.",
        ],
        SHEET,
    )
    assert good.ok and good.rate == 1.0 and good.numbers >= 9
    bad = verify(
        [
            "Net liabilities of £12m.",  # a unit slip: £1.2m → £12m
            "The PD is 83%.",  # a decimal slip
            "Accounts were filed 140 days late on 5 May 2022.",  # invented
        ],
        SHEET,
    )
    assert not bad.ok
    assert set(bad.unverified) == {"£12m", "83%", "140", "5 May 2022"}
    assert len(bad.flagged_sentences) == 3


def test_real_world_wording_is_recognised() -> None:
    """Seen in live memos: abbreviated months, typographic spaces and minus signs, and a
    fall written as "down 8%" when the fact sheet says "changed -8%"."""
    sheet = SHEET | {
        "mitigants": ["Company is 12.4 years old", "Cash changed -8% on the prior year"]
    }
    good = verify(
        [
            "The balance sheet at 31 Dec 2023 shows net liabilities of \u00a31.2\u202fm.",
            "Cash fell 8% (\u22128% year on year) to \u00a345k at the Dec 2023 year end.",
        ],
        sheet,
    )
    assert good.ok, good.unverified
    assert [(m.kind, m.text) for m in extract("on 31 Mar 2025, in Sept 2025")] == [
        ("date", "31 Mar 2025"),
        ("date", "Sept 2025"),
    ]
    assert verify(["Accounts to 30 Sep 2021."], sheet).unverified == ["30 Sep 2021"]
    assert verify(["Current assets cover creditors 0.75 times."], sheet).ok
    assert verify(["It filed late 3 times."], sheet).ok  # "times" may restate a count
    # but a ratio written with × must be a ratio in the facts, not any number in the sheet
    assert verify(["Interest cover of 3.0×."], sheet).unverified == ["3.0×"]
    # the live failure prompt v2 fixes: exact pounds read as thousands must be caught
    tiny = {"as_of": "2025-03-01", "financials": {"net_assets": 327.0}}
    assert verify(["Net assets of £327."], tiny).ok
    assert verify(["Net assets of £327k."], tiny).unverified == ["£327k"]


def test_facts_are_typed() -> None:
    facts = collect_facts(SHEET)
    assert 8.34 in facts.percent and 0.75 in facts.multiple
    assert date(2023, 12, 31).toordinal() in facts.dates and 2025 in facts.years
    assert 94.0 in facts.count  # from the driver sentence


# ---------------------------------------------------------------- generate / check / retry
class Scripted:
    def __init__(self, replies: list[dict[str, Any] | str | Exception]) -> None:
        self.replies = replies
        self.prompts: list[str] = []

    def __call__(
        self, alias: str, messages: list[dict[str, str]], *, json_mode: bool, max_tokens: int
    ) -> LLMResponse:
        self.prompts.append(messages[-1]["content"])
        reply = self.replies[min(len(self.prompts), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return LLMResponse(reply if isinstance(reply, str) else json.dumps(reply), model="fake")


def memo(summary: str, review: str = "2025-09-01") -> dict[str, Any]:
    return {
        "summary": summary,
        "key_risks": ["Accounts filed 94 days late."],
        "mitigants": ["Trading for 12.4 years."],
        "recommended_action": "reduce_limit",
        "review_date": review,
        "figures_cited": ["£1.2m", "8.3%"],
    }


def client(tmp_path: Path, backend: Scripted) -> LLMClient:
    return LLMClient(backend, tmp_path / "llm")


def test_wrong_number_is_corrected_on_retry(tmp_path: Path) -> None:
    backend = Scripted(
        [
            memo("Net liabilities of £12m and a 12-month PD of 8.3% warrant a lower limit."),
            memo("Net liabilities of £1.2m and a 12-month PD of 8.3% warrant a lower limit."),
        ]
    )
    result = generate_memo(client(tmp_path, backend), SHEET)
    assert result.status == "verified" and result.attempts == 2
    assert "£12m" in backend.prompts[1]  # the correction names the bad number


def test_persistent_errors_are_flagged_not_shipped(tmp_path: Path) -> None:
    backend = Scripted(
        [memo(f"Net liabilities of £{n}m, attempt with an invented figure.") for n in (12, 13, 14)]
    )
    result = generate_memo(client(tmp_path, backend), SHEET)
    assert result.status == "flagged" and result.attempts == MAX_ATTEMPTS
    assert result.verification is not None and result.verification.flagged_sentences


def test_bad_json_retries_and_bad_review_date_is_replaced(tmp_path: Path) -> None:
    backend = Scripted(
        ["not json", memo("Net liabilities of £1.2m; PD 8.3% over 12 months.", review="2030-01-01")]
    )
    result = generate_memo(client(tmp_path, backend), SHEET)
    assert result.status == "verified" and result.memo is not None
    assert result.memo.review_date == date(2025, 8, 30)  # outside the window → as_of + 182 days


def test_llm_outage(tmp_path: Path) -> None:
    result = generate_memo(client(tmp_path, Scripted([LLMUnavailableError("down")])), SHEET)
    assert result.status == "unavailable" and result.memo is None
