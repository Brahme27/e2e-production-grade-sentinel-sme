# 02: Judging fairly

**Files:** `src/sentinel/models/metrics.py`, `src/sentinel/models/train.py`

## What it is
The rules for marking the exam, fixed before anyone saw the answers.

| Split | Landmarks | Used for |
|---|---|---|
| train | 2020-05, 2021-02, 2021-10, 2022-03, 2022-10 | fitting the models |
| valid | 2023-08 | tuning, choosing the champion, calibration, conformal thresholds |
| test | 2024-05, 2025-03 | the final mark, looked at once |

## Why it matters
Companies fail in waves: Covid support propped firms up in 2020–21, then rising interest
rates and energy costs tipped many over in 2022–23. A model judged on a random shuffle of
the same years would look better than it is. Splitting **by time** asks the honest question:
*trained on the past, how does it do on a future it never saw?*

**Analogy:** practising on past exam papers, then sitting this year's paper. Marking
yourself on questions you have already seen proves nothing.

## How it works
- **Weights everywhere.** The sample keeps 1 in 4 likely failures but only 1 in 400 ordinary
  companies. Every metric is computed with weights (1 ÷ sampling rate), so it describes the
  real population of about 5 million companies, not the sample.
- **Metrics a credit team reads:**
  - *AUC*: the chance that a random failing firm is ranked above a random survivor
    (0.5 = coin toss, 1.0 = perfect). Gini = 2 × AUC − 1.
  - *PR-AUC*: precision against recall. It is harsh when failures are rare (~0.5% a year).
  - *KS*: the biggest gap between the score distributions of failures and survivors.
  - *Capture in the riskiest 10%*: the share of next year's failures among the 10% of
    companies ranked riskiest. This is the number a portfolio manager cares about.
  - *ECE* (after calibration, phase 08): how far predicted probabilities sit from reality.
- **Champion rule:** the best *validation* AUC wins. Test numbers are reported for every
  model, but they cannot change the choice.
- **Segments:** test AUC is also broken down by accounts type, SIC section and landmark, so a
  weakness hidden in the average shows up.

## How to run
```bash
uv run poe train && cat reports/model_comparison.json
```

## What you should see
`reports/model_comparison.json` holds `models` (valid and test metrics per rung),
`champion`, `segments`, `ablations`, `conformal` and `survival`. Every number in the README
and in `docs/RESULTS.md` is copied from this file by `uv run poe results`, never typed in by
hand.
