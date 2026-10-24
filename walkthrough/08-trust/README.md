# Phase 08: Trust ("probabilities that mean what they say")

**Files:** `src/sentinel/models/calibrate.py`, `src/sentinel/models/conformal.py`

A ranking is not enough for a credit decision. "PD 2%" must mean that about 2 in 100 such
companies fail, and a "high risk" band must come with a stated error rate.

| Chunk | What happens |
|---|---|
| [01-calibration.md](01-calibration.md) | Isotonic regression turns sample scores into real-world probabilities |
| [02-conformal-risk-bands.md](02-conformal-risk-bands.md) | low / watch / high / critical, with a coverage guarantee per sector |
| [03-promotion-gate.md](03-promotion-gate.md) | A new model only replaces the old one if it is calibrated and no worse |

## Reproduce this phase
```bash
uv run poe train
uv run pytest tests/unit/test_models.py -k "calibr or conformal"
uv run pytest tests/unit/test_train.py
```
