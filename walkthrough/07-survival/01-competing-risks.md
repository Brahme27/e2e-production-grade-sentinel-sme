# 01: Competing risks

**File:** `src/sentinel/models/survival.py` (`CauseSpecificCox`)

## What it is
Every company in the data ends its story in one of three ways:

| Cause | Meaning | Example |
|---|---|---|
| 1 | **Insolvency** (a credit loss) | administration, creditors' voluntary liquidation, winding-up order |
| 2 | **Solvent exit** (no loss) | voluntary strike-off, members' voluntary liquidation (the owners close a healthy firm) |
| 0 | Still trading at the end of follow-up (censored) | |

## Why it matters
Roughly 1 in 10 small UK companies closes down in a typical year, but only about 1 in 200
becomes insolvent. A company that has already closed tidily *cannot* later become
insolvent. The textbook shortcut treats closures as "not yet failed" and computes
1 − exp(−cumulative insolvency hazard). That quietly assumes closed firms are still out
there and still at risk, so it **overstates** insolvency, and the error grows with the
horizon.

**Analogy:** estimating how many runners in a marathon will pull a hamstring. Runners who
stop for a coffee and go home cannot pull one later. Counting them as still running inflates
your injury forecast.

## How it works
Two Cox proportional-hazards models share the same features (age, overdue filings,
lateness, petitions, net worth, cash, and so on):

```
h1(t|x) = h1,0(t)·exp(x·β1)       hazard of insolvency
h2(t|x) = h2,0(t)·exp(x·β2)       hazard of a solvent exit
S(t|x)  = exp(−H1(t|x) − H2(t|x)) probability of still being on the register
CIF1(t|x) = Σ h1(tj|x) · S(tj−|x)  cumulative incidence of insolvency
```

The **cumulative incidence function** (CIF) adds up, day by day, "the chance you are still
around" times "the chance you fail today". The naive single-risk number is kept alongside
it, so the size of the bias is measured, not just asserted.

- Population weights go into both Cox fits, rescaled to average 1. That changes neither the
  coefficients nor the baseline hazard, but steadies the fitting.
- Missing values are filled with training medians (Cox needs a dense matrix). Each feature
  is then standardised and clipped at ±8 standard deviations. Day counts run into the
  thousands, and unscaled they overflow `exp(x·β)`: the first real-data run failed exactly
  that way.
- A feature with no spread in training is dropped. One example is petitions before the
  Gazette harvest has run.
- A small ridge penalty (0.01) keeps the fits stable with correlated features. If a fit
  still fails, it retries with 10× the penalty and smaller Newton steps.
- `hazard_ratios()` lists each feature's multiplier on the insolvency hazard **per standard
  deviation** (e.g. 2.0 means "one standard deviation higher doubles the hazard, other
  things equal").

## Tech and why
| Tool | Why |
|---|---|
| lifelines `CoxPHFitter` | mature, supports case weights, exposes baseline hazards so the CIF can be built by hand |
| numpy | the CIF is a few lines of vector algebra over the shared event-time grid |

## What you should see
In `reports/model_comparison.json` → `survival.horizons`: for each horizon the predicted
CIF, the naive single-risk prediction (always higher) and the observed incidence.
