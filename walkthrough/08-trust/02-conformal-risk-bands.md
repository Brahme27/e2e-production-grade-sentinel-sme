# 02: Conformal risk bands

**File:** `src/sentinel/models/conformal.py` · **Decision record:** `docs/adr/0005-*.md`

## What it is
Four bands, each with a stated promise:

| Band | Threshold | Promise (on new data like the calibration year) |
|---|---|---|
| low | below *watch* | at most ~10% of future failures end up here |
| watch | 10th percentile of PD among firms that **did** fail | ≥ 90% of failures are banded watch or worse |
| high | 90th percentile of PD among firms that **did not** fail | at most ~10% of healthy firms are flagged high |
| critical | 97.5th percentile among firms that did not fail | at most ~2.5% of healthy firms are flagged critical |

## Why it matters
Plain conformal prediction answers "which outcomes are plausible?". With ~0.5% failing,
the honest 90% answer is nearly always just "it won't fail": correct, and useless. A credit
team asks something different: **of the firms that will fail, how many will we have
flagged?** Label-conditional ("Mondrian") conformal answers exactly that.

**Analogy:** airport security tuned so it catches at least 9 in 10 prohibited items, while
stopping no more than 1 in 10 innocent passengers for a second look.

## How it works
- Thresholds are weighted quantiles of calibrated PD on the validation landmark, with the
  finite-sample correction that makes the guarantee hold for small groups.
- **Per sector:** each SIC section with at least 30 failures in calibration gets its own
  thresholds. Construction, hospitality and retail fail at very different rates, and a
  single cut-off would over-flag some and miss others. Smaller sectors fall back to pooled
  thresholds.
- It is checked on test: `failure_coverage` (target ≥ 90%) and `survivor_high_rate`
  (design ≤ ~10%), overall and per sector.
- **Caveat:** the guarantee assumes the future looks like the calibration year. When the
  economy shifts, coverage can drift. The monthly backtest (phase 11) watches for this and
  raises an alert below 85%.

## What you should see
`conformal.failure_coverage`, `conformal.survivor_high_rate` and `conformal.by_sector` in
`reports/model_comparison.json`, and a band on every score from the API.
