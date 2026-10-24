# 02: Checking the curves

**File:** `src/sentinel/models/survival.py` (`aalen_johansen`, `BoostedSurvival`), `train.py` (`_survival`)

## What it is
Three checks that the curves are right on the test landmarks (2024-05, 2025-03):

1. **Observed truth: Aalen–Johansen.** A model-free count of what actually happened: the
   weighted share of companies that became insolvent by each horizon, correctly handling
   firms that closed tidily or were still trading when follow-up ended (2026-10-01).
2. **Ranking: time-dependent AUC.** At 6, 12, 18 and 24 months: among companies whose
   outcome by that date is known, are those that failed ranked above those that did not?
3. **A non-linear rival.** Gradient-boosted survival (scikit-survival) on a 40,000-row
   subsample. Does it rank better than the Cox curves?

## Why it matters
A survival curve can look plausible and still be wrong on average. Comparing the mean
predicted CIF with Aalen–Johansen shows whether the *level* is right. AUC shows whether the
*ordering* is right. Both matter: one for pricing, the other for picking which accounts to
review.

**Analogy:** a weather forecaster is judged on two things. Did it rain about as often as
they said (calibration)? And did they warn on the days it actually rained (ranking)?

## How it works
- A company still trading when its follow-up ended before horizon *h* has an unknown
  outcome at *h*. It is left out of that horizon's AUC instead of being counted as a
  survivor.
- Aalen–Johansen walks through event times in order. At each one, insolvencies add
  `survival-so-far × (insolvencies ÷ at risk)` to the incidence, and *any* exit lowers
  survival-so-far.
- The boosted model only gives a risk score, not a calibrated curve, so it is judged on AUC
  only.

## How to run
```bash
uv run poe train
python -c "import json; print(json.dumps(json.load(open('reports/model_comparison.json'))['survival'], indent=1))"
```

## What you should see
Four rows (`182d`, `365d`, `548d`, `730d`), each with `auc_cox`, `auc_boosted`,
`observed_incidence`, `predicted_cif` and `predicted_single_risk`. The single-risk number
sits above the CIF, and the gap widens with the horizon.
