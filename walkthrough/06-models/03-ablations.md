# 03: Ablations ("what is each kind of evidence worth?")

**File:** `src/sentinel/models/train.py` (`ABLATIONS`, `_ablations`)

## What it is
The champion LightGBM settings are retrained seven times, each with a different set of
feature groups:

| Run | Feature groups |
|---|---|
| financial_only | balance-sheet ratios only (the classic approach) |
| filing_only | filing behaviour only (late, overdue, year-end changes) |
| register_only | age, type, sector, charges, strike-off notices |
| register+filing | everything Companies House says, without any accounts figures |
| all_but_gazette | everything except petitions and notices |
| all | the full model |
| all+macro | plus Bank Rate and its change over the year |

## Why it matters
It answers questions a lender would ask before paying for data:
- *Do I need the balance sheet at all?* Most UK small companies file "micro-entity"
  accounts with almost no figures, so filing behaviour may carry more signal.
- *How much do winding-up petitions add?* A petition is a strong, late signal: valuable,
  but by then it is often too late to act.
- *Does the economy matter once firm-level data is in?*

**Analogy:** taking ingredients out of a recipe one at a time to see which ones you would
actually miss.

## How it works
Same tuned hyper-parameters, same splits, only the columns change. That isolates the value
of the evidence from the value of tuning. Results go to `ablations` in
`reports/model_comparison.json` and a table in `docs/RESULTS.md`.

## How to run
```bash
uv run poe train                 # ablations run after the ladder
uv run poe train --skip ablations
```
