# 01: The model ladder

**Files:** `src/sentinel/models/binary.py`, `src/sentinel/models/features.py`

## What it is
Five models, each a step up from the one before:

| Rung | Model | What it knows |
|---|---|---|
| B0 | Rules | "Flag it if net worth is negative or the accounts are overdue" (what a junior analyst does) |
| B1 | Taffler / Altman-style logistic | Five classic balance-sheet ratios, the 1970s–80s textbook approach |
| M1 | Logistic regression | Every feature, one weight each |
| M2 | EBM (Explainable Boosting Machine) | One learned curve per feature plus 10 pairwise effects; still readable |
| M3 | LightGBM, tuned with Optuna | Hundreds of small decision trees; the most flexible |

## Why a ladder
A fancy model is only worth its complexity if it beats the simple ones by a margin that
matters. Showing every rung makes that margin visible, and it gives a credit committee a
fallback they already understand.

**Analogy:** before buying a satnav, check it actually beats the paper map and the friend
who knows the roads.

## How it works
- `Preprocessor` (in `features.py`) fixes the feature list, turns categories (company type,
  SIC section, accounts category) into pandas categories, and clips extreme ratios at
  percentiles learned on the training landmarks only.
- Linear models also get median imputation, a "was missing" flag for every gap, one-hot
  categories and standard scaling. A missing balance sheet is itself information: tiny
  micro-entity accounts are often filed as scans, and those firms behave differently.
- EBM and LightGBM handle missing values natively.
- Models train on the enriched case–control sample. Over-representing failures acts like
  class weighting, but unlike SMOTE it never invents fake companies. The scores are
  turned into honest probabilities afterwards (phase 08).
- **Tuning:** Optuna tries 30 LightGBM settings (trees, learning rate, leaves, sampling,
  regularisation) and keeps the best *validation* AUC. Test is never touched.

## Tech and why
| Tool | Why |
|---|---|
| scikit-learn | the standard logistic regression and scaler |
| interpret-core (EBM) | a glass-box model regulators like, often within a point of GBM accuracy |
| LightGBM | fast, CPU-friendly gradient boosting with native missing-value and category handling |
| Optuna | efficient search (TPE sampler), seeded so it is reproducible |

## How to run
```bash
uv run poe train
```

## What you should see
Log lines `model name=B0_rules ...` through `model name=M3_lightgbm`, with validation and test AUC
for each, then `champion name=... promoted=...`.
