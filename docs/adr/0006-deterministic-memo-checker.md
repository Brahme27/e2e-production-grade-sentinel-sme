# ADR 0006: Check the LLM's numbers with code, not with another LLM

**Status:** accepted · **Date:** 2026-10-24

## Context
The credit memo is written by an open-weight LLM (gpt-oss-120b via Groq). In credit, one
wrong figure ("net liabilities of £12m" for £1.2m) can mislead a credit committee. A common
pattern is to ask a second LLM to judge the first one's faithfulness.

## Decision
A **deterministic numeric-faithfulness checker** (`memo/checker.py`):
1. The LLM receives only a JSON **fact sheet** (figures, ratios, PD curve, band, reasons) and
   is told it summarises evidence for a human; it does not make the decision.
2. Every money amount, percentage, multiple, date, year and count in the memo is extracted
   with regular expressions and matched to the fact sheet **by type**, within the precision
   it was displayed with (£1.2m matches £1,234,000; £12m does not; 8.3% matches 0.0834).
3. Any unverified number triggers a regeneration that names the offending numbers (at most
   two); if problems remain, the memo is returned **flagged**, with the sentences
   highlighted in the console, never silently shipped.
4. The verified-number rate is a Prometheus metric with an alert (`MemoFaithfulnessLow`).

## Why
- A judge LLM is itself probabilistic; an arithmetic check is not. The property we need
  ("no number that isn't in the evidence") is mechanically checkable, so check it
  mechanically.
- It is fast (milliseconds), free, and works offline in tests.

## Limits (stated in the model card)
- Magnitudes are checked, signs are not: "net assets of £1.2m" for a value of −£1.2m would
  pass. Wording carries the sign, and the prompt asks for "net liabilities" in that case.
- The checker verifies *numbers*, not reasoning. A memo could cite true figures and draw a
  questionable conclusion, which is why a human underwriter reads it and the model, not the
  memo, produces the score.
