# 03: From 40 million company-dates to 216,000 rows, without biasing anything

**Files:** `src/sentinel/dataset.py` (`sample`), `configs/sample.yaml` · **Tests:** `tests/unit/test_features.py`

## The problem
Eight landmarks × 4–5 million active companies ≈ **38 million** company-dates. The cheap
features (register, filing behaviour, Gazette) are computed for all of them. But the
balance-sheet figures need one accounts document each, at about 1.4 seconds per fetch.
That would be years of downloading.

And only ~0.5% of companies fail in a year: a random sample of 25,000 would hold about 125
failures per landmark, too few to learn from.

## The answer: a stratified sample with weights
1. **Screen** every company with a cheap signal: does the register or the Gazette show *any*
   liquidation or administration within two years, solvent or not?
2. Keep **25%** of screened companies and **0.25%** of everyone else.
3. Give every row a **weight** = 1 / its chance of being picked (4 or 400).

Every metric, calibration and base rate then uses the weights, so the sample behaves like
the whole population: 400 companies stand behind each "ordinary" row. The weights add up
to the real number of companies: 4.13 million for May 2020, against 4.11 million actually
on the register.

**Analogy:** an election poll that deliberately interviews more people in small towns, then
weights each answer so the result matches the whole country.

## Why screen on *signals*, not on the final label
Labels improve when the Gazette harvest finishes (it takes a night at the Gazette's polite
pace). Because the sample is drawn from signals plus one fixed random number per company
and landmark, refining the labels later never invalidates the weights. A re-run only *adds*
newly screened companies.

## Real numbers
| Landmark | Rows | Screened (kept at 25%) | Population the weights represent |
|---|---|---|---|
| 2021-10-01 | 27,845 | 16,729 | 4.51 m |
| 2022-03-01 | 29,770 | 18,384 | 4.63 m |
| 2022-10-12 | 32,248 | 20,794 | 4.66 m |
| 2023-08-01 | 29,904 | 17,821 | 4.90 m |
| 2024-05-01 | 31,364 | 18,663 | 5.16 m |
| 2025-03-01 | 25,563 | 13,079 | 5.05 m |
| **all 6** | **176,694** | | |

## How to run
```bash
uv run python -m sentinel.dataset sample
```
