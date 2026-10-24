# 02: Financial ratios from the latest accounts

**File:** `src/sentinel/features/financial.py`

## What it is
For each sampled company, we take its **newest accounts known at the landmark** (if a year
was filed twice, the amended filing), fetch that single document with one range request,
parse it (phase 03), and compute ratios in the tradition of the classic UK and US
failure-prediction scores (Taffler 1983; Altman's Z'' for private firms):

| Ratio | Meaning | Why it predicts failure |
|---|---|---|
| Working capital ÷ total assets | short-term cushion | negative means bills due exceed liquid assets |
| Net worth ÷ total assets | how much the owners have at stake | negative = liabilities exceed assets |
| Short-term creditors ÷ total assets | reliance on suppliers and HMRC | stretched creditors are an early sign |
| Current ratio, cash ratio | can it pay this year's bills? | below 1 is a warning |
| Retained earnings ÷ assets | accumulated profits | young or loss-making firms have little |
| Year-on-year change in net worth, cash, short-term debt | the trend | every account shows last year too |
| "Turned negative" | net worth went from ≥ 0 to < 0 | a classic trigger for creditors |
| How many fields it reported at all | thin accounts | micro-entities file the minimum; *what is missing* is informative |

Ratios of tiny numbers can explode (a £3 denominator), so each is clipped to the 1st–99th
percentile **of the training data** before the linear models see it.

## When there are no figures
About a third of companies have no machine-readable accounts (paper filings, or none yet).
They keep `has_financials = False` and the model relies on their filing behaviour. We never
invent numbers for them.

**Analogy:** the medical file shows the last two blood tests. The trend between them matters
as much as either result.

## How to run
```bash
uv run python -m sentinel.dataset financials   # ~2 hours, resumable
```
