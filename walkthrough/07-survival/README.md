# Phase 07: Survival ("when, not just if")

**File:** `src/sentinel/models/survival.py`

A 12-month yes/no is useful, but a lender with a 3-year loan wants the whole curve: the
chance of insolvency within 6, 12, 18 and 24 months. And there is a catch: companies also
leave the register *without* failing.

| Chunk | What happens |
|---|---|
| [01-competing-risks.md](01-competing-risks.md) | Insolvency vs a tidy closure: why ignoring closures overstates risk |
| [02-checking-the-curves.md](02-checking-the-curves.md) | Observed incidence (Aalen–Johansen), time-dependent AUC, a boosted alternative |

## Reproduce this phase
```bash
uv run poe train                                   # survival runs after the ladder
uv run pytest tests/unit/test_models.py -k "cox or aalen or survival"
```
