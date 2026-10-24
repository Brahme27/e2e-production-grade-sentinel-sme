# Phase 05: Features ("describing a company the way a credit analyst would")

About 55 features in four groups, every one computed as of the landmark date.

| Chunk | What happens |
|---|---|
| [01-register-and-filing-behaviour.md](01-register-and-filing-behaviour.md) | Overdue filings, late accounts, year-end changes, charges, petitions |
| [02-financial-ratios.md](02-financial-ratios.md) | Balance-sheet ratios and trends from the latest accounts |
| [03-building-it-on-a-laptop.md](03-building-it-on-a-laptop.md) | 38 million company-dates on 8 GB of RAM: buckets, streaming, resumable fetching |

## Reproduce this phase
```bash
uv run poe dataset          # population -> sample -> financials -> gold
uv run pytest tests/unit/test_features.py tests/unit/test_dataset.py
```
