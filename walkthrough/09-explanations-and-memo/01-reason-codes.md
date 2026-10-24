# 01: Reason codes

**File:** `src/sentinel/explain/reasons.py`

## What it is
For each scored company, the model's own breakdown of its prediction: how much each fact
pushed the risk up (a *driver*) or down (a *mitigant*), turned into a sentence:

> **Raising the risk:** Last accounts filed 94 days after the deadline · A winding-up petition
> in the last 12 months · Liabilities exceed assets (negative net worth)
> **Lowering it:** Company is 18.2 years old · Cash is 22% of total assets

## How it works
- **LightGBM** (the usual champion): its built-in TreeSHAP gives every feature's exact
  contribution to the log-odds of failure for this one company.
- **EBM** (the glass box): additive by design, so each term's score *is* its contribution;
  pairwise terms are split evenly between their two features.
- **Logistic models:** coefficient × standardised value.

Each feature has a sentence template filled with the company's **raw** values (not the
clipped training values), so the numbers read naturally. A feature with no sentence, or a
missing value, never produces a reason.

**Analogy:** a teacher's mark scheme. Not just "62%", but "+10 for method, −5 for units, −3
for a missing diagram".

## Why it matters
A credit committee (and a regulator, under SS1/23) needs to see *why*, and an applicant
declined credit may ask. Reasons that come from the model itself, not a separate
"explainer", cannot disagree with the score.

## How to run
```bash
curl -H "X-API-Key: $SENTINEL_API_KEY" http://localhost:8000/v1/companies/01234567/explain
```
