# 02: The credit memo, and the checker that keeps it honest

**Files:** `src/sentinel/memo/checker.py`, `generate.py`, `src/sentinel/llm/client.py` · **Tests:** `tests/unit/test_memo.py`

## What it is
A one-click credit memo: a summary, key risks, mitigants, a suggested action (approve /
approve with conditions / reduce limit / decline / refer) and a review date. It is written
by an open-weight LLM (gpt-oss-120b on Groq's free tier) **from a fact sheet only**: the
company's figures, PD curve, band and reason sentences.

## The problem with LLMs and numbers
LLMs are fluent and occasionally wrong in exactly the way that matters in credit: £1.2m
becomes £12m, 8.3% becomes 83%, a date appears from nowhere.

## The checker (code, not another LLM)
1. Extract every number from the memo by type: money (£1.2m, £45k), percentages, multiples
   (0.75×), dates ("31 March 2024"), years, counts ("94 days").
2. Collect the fact sheet's numbers, typed the same way (a PD of 0.0834 is citable as 8.3%;
   a reason sentence "94 days after the deadline" makes 94 citable).
3. Match each memo number to a fact **within the precision it was written with**: "£1.2m"
   allows about ±£60k, so £1,234,000 passes and £12m fails.
4. If anything fails, regenerate, telling the model exactly which numbers were wrong (at
   most twice). If it still fails, return the memo **flagged**, with those sentences
   highlighted in the console.

**Analogy:** a sub-editor who checks every figure in an article against the source
spreadsheet before it goes to print, and doesn't care how well written it is.

## What the tests prove
- A faithful memo (£1.2m, 8.3%, 11.2% at 18 months, 94 days, 31 December 2023) passes.
- £12m (unit slip), 83% (decimal slip), "140 days" and "5 May 2022" (invented) are caught.
- A wrong first draft is corrected on retry; a persistently wrong one is flagged, not shipped.
- Malformed JSON, an out-of-range review date and an LLM outage are all handled.

## What happened on real companies
`uv run python -m sentinel.memo.evaluate -n 25` writes memos for 25 randomly drawn active
companies and records what the checker found (`reports/memo_eval.json`).

| Prompt | Memos fully verified | Clean on the first draft | Figures traced |
|---|---|---|---|
| memo-v1 | 17 of 25 | 14 | 94.6% |
| memo-v2 | **25 of 25** | 24 | **100%** (340 of 340) |

**First, the checker had to learn how LLMs write numbers.** Its first pass flagged correct
figures written as "31 Mar 2025", "£4.0 m" (with a narrow space), "down 8%" (the fact sheet
said "changed −8%") and "3.67 times". Each became a test and a fix.

**Then it caught a real, systematic error.** Small companies report small numbers: net assets
of £327. The LLM kept assuming accounts in thousands and wrote "£327k", or "£1.0m" for £1.
Every one was flagged. One line in prompt v2 ("money values are exact pounds, never
thousands") took verified memos from 17 to 25 of 25.

**Analogy:** a proof-reader who checks every figure against the source does more than catch
typos. After a while they notice the writer *always* adds three zeros, and they tell them.

## Limits
It checks *numbers*, not reasoning, and magnitudes, not signs (the wording "net
liabilities" carries the sign). A person still reads the memo; the model, not the memo,
produces the score.

## How to run
```bash
uv run pytest tests/unit/test_memo.py -v
```
