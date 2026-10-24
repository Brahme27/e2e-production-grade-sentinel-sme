# ADR 0005: Risk bands from weighted, label-conditional conformal prediction

**Status:** accepted · **Date:** 2026-10-24

## Context
The plan asked for conformal risk bands with a coverage guarantee, using MAPIE. Two facts
about this problem make the textbook version unhelpful:
1. **Rare events.** About 0.5% of companies fail in a year. A 90% conformal prediction set
   for "fails / doesn't fail" is almost always just {doesn't fail}: valid on average, and
   useless to a credit team.
2. **A weighted sample.** Training data is case–control sampled with weights (ADR 0002).
   Standard split conformal assumes the calibration rows are exchangeable with the
   population; here they are not without the weights.

## Decision
**Label-conditional (Mondrian) split conformal with weighted quantiles**, implemented in
`models/conformal.py` (~80 lines), calibrated on the validation landmark:
- *watch* threshold = the weighted 10th percentile of calibrated PD among firms that **did**
  fail → future failures land in "watch" or worse with ≥ 90% probability;
- *high* / *critical* thresholds = the weighted 90th / 97.5th percentiles among firms that
  did **not** fail → at most ~10% / ~2.5% of survivors are flagged that strongly;
- thresholds per SIC section (Mondrian by group), with a pooled fallback for sectors with
  fewer than 30 failures, so each sector gets its own guarantee.

The guarantee is stated as the credit team's question: *"of the companies that will fail,
how many does the watch-list catch?"*. It is tested on synthetic data and reported on the
out-of-time test landmarks, overall and per sector.

## Why not MAPIE
MAPIE's classifiers target marginal set coverage and do not take sampling weights; adapting
them would have hidden the two choices that matter (conditioning on the label, weighting the
quantile) inside a wrapper. The implementation is small, transparent and unit-tested.

## Caveat
Conformal guarantees assume the calibration year and the future are exchangeable. Insolvency
rates move with the economy, so coverage is **monitored**, not assumed. The backtest
(`monitoring/backtest.py`) and the test-landmark report check it as outcomes mature.
