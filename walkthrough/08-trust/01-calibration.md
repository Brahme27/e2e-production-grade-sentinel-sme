# 01: Calibration

**File:** `src/sentinel/models/calibrate.py`

## What it is
A mapping from the model's raw score to a probability of insolvency within 12 months
(the **PD**, probability of default) that matches what really happens in the population.

## Why it matters
The models learn from a sample in which failing companies are heavily over-represented
(1 in 4 kept, versus 1 in 400 ordinary firms). Their raw outputs rank well, but they are far
too high: a raw 0.3 might really mean 1%. Pricing, provisions (expected loss = PD ×
exposure × loss given default) and limits all need the real number.

**Analogy:** a bathroom scale that always reads 5 kg heavy still tells you who is heavier.
To know anyone's actual weight, you have to correct it against a known weight.

## How it works
- **Isotonic regression:** a stair-step curve that only ever goes up, so a riskier score
  never gets a lower PD. It is fitted on the **validation** landmark (2023-08), separate
  from the training landmarks, with population weights, so it learns real-world frequencies.
- It is judged on **test** with **ECE** (expected calibration error): group companies into
  10 bins by predicted PD, compare the average prediction with the observed failure rate in
  each, and take the weighted average gap. With a ~0.5% base rate, an ECE of 0.002 means
  predictions are off by about 0.2 percentage points on average.
- `calibration_test` in the report holds the 10 bins, for a reliability chart.

## Tech and why
scikit-learn `IsotonicRegression`: no shape assumption (unlike Platt's logistic curve), and
with tens of thousands of validation rows there is enough data not to overfit.

## What you should see
`ece` and `mean_pd` per model under `models.<name>.test` in `reports/model_comparison.json`.
`mean_pd` should be close to that split's `base_rate`.
