# Phase 06: Models ("from a junior analyst's rule to a tuned model")

**Files:** `src/sentinel/models/` (`features.py`, `binary.py`, `metrics.py`, `train.py`)

One question per company and landmark date: *will it become insolvent in the next 12 months?*
Five answers of rising sophistication, all judged the same way on years they never saw.

| Chunk | What happens |
|---|---|
| [01-the-model-ladder.md](01-the-model-ladder.md) | B0 rules → B1 classic ratios → M1 logistic → M2 EBM → M3 LightGBM |
| [02-judging-fairly.md](02-judging-fairly.md) | Out-of-time splits, population weights, the metrics a credit team reads |
| [03-ablations.md](03-ablations.md) | What each kind of evidence (filing behaviour, balance sheet, petitions) is worth |

## Reproduce this phase
```bash
uv run poe train                       # tunes, compares, calibrates, writes reports/model_comparison.json
uv run poe train --trials 5         # quicker tuning
uv run pytest tests/unit/test_models.py tests/unit/test_train.py
```
