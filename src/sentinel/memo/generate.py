"""Credit memo: an LLM summarises the model's evidence; the checker vets every number.

The LLM is a writer, not a decision-maker: it gets a JSON fact sheet and must produce a
structured memo for a human underwriter. Any number it cannot trace to the fact sheet
triggers a regeneration with the problems listed (at most twice); if problems remain, the
memo is returned with those sentences flagged rather than silently shipped.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from sentinel.llm.client import LLMClient, LLMUnavailableError
from sentinel.memo.checker import Verification, verify

# v2: money is stated in exact pounds. v1 memos read small micro-entity figures as
# thousands (net assets of 327.0 became "£327k"); the checker flagged every one.
PROMPT_VERSION = "memo-v2"
MAX_ATTEMPTS = 3  # the first draft plus at most two corrections
REVIEW_WINDOW_DAYS = 548
Action = Literal["approve", "approve_with_conditions", "reduce_limit", "decline", "refer"]

SYSTEM = """You write credit memos for UK SME credit analysts. You are not making the decision;
you are summarising model evidence for a human underwriter.
Rules:
1. Use ONLY the facts in the JSON fact sheet. Every number, percentage and date you write
   must appear in the fact sheet (you may round, e.g. £1,234,000 → £1.2m, 0.0834 → 8.3%).
2. Money values are exact pounds, never thousands: 327.0 is £327 and 5180.0 is £5,180.
   Many small companies really are that small.
3. Do not invent figures, trends, causes or events. If something is missing, say it is not
   available.
4. Be concise and neutral. British English. No legal or regulatory advice.
5. recommended_action is one of: approve, approve_with_conditions, reduce_limit, decline,
   refer. review_date is an ISO date after the fact sheet's as_of date.
Reply with JSON only:
{"summary": "...", "key_risks": ["..."], "mitigants": ["..."],
 "recommended_action": "...", "review_date": "YYYY-MM-DD", "figures_cited": ["..."]}"""


class Memo(BaseModel):
    summary: str = Field(min_length=20, max_length=1500)
    key_risks: list[str] = Field(default_factory=list, max_length=8)
    mitigants: list[str] = Field(default_factory=list, max_length=8)
    recommended_action: Action
    review_date: date
    figures_cited: list[str] = Field(default_factory=list)

    def texts(self) -> list[str]:
        return [self.summary, *self.key_risks, *self.mitigants]


@dataclass
class MemoResult:
    memo: Memo | None
    verification: Verification | None
    attempts: int
    status: Literal["verified", "flagged", "unavailable"]
    error: str = ""


def _messages(sheet: dict[str, Any], feedback: str = "") -> list[dict[str, str]]:
    user = "Fact sheet:\n" + json.dumps(sheet, indent=1, default=str)
    if feedback:
        user += (
            f"\n\nYour previous draft cited numbers that are NOT in the fact sheet: {feedback}."
            " Rewrite it using only fact-sheet numbers."
        )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def generate_memo(llm: LLMClient, sheet: dict[str, Any]) -> MemoResult:
    as_of = date.fromisoformat(str(sheet["as_of"]))
    feedback = ""
    memo: Memo | None = None
    check: Verification | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            raw = llm.complete_json(
                _messages(sheet, feedback), alias="reasoning-large", max_tokens=1200, purpose="memo"
            )
            memo = Memo.model_validate(raw)
        except LLMUnavailableError as exc:
            return MemoResult(None, None, attempt, "unavailable", str(exc))
        except (ValidationError, ValueError) as exc:
            feedback = f"(invalid JSON structure: {str(exc)[:200]})"
            continue
        if not as_of < memo.review_date <= date.fromordinal(as_of.toordinal() + REVIEW_WINDOW_DAYS):
            memo = memo.model_copy(
                update={"review_date": date.fromordinal(as_of.toordinal() + 182)}
            )
        check = verify(memo.texts(), sheet | {"review_date": memo.review_date.isoformat()})
        if check.ok:
            return MemoResult(memo, check, attempt, "verified")
        feedback = ", ".join(sorted(set(check.unverified)))
    return MemoResult(memo, check, MAX_ATTEMPTS, "flagged" if memo else "unavailable", feedback)
