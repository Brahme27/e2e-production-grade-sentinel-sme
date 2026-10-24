# Phase 04: Labels and time ("who failed, when, and what did we know at the time?")

The most important design decisions in the project: what counts as failure, when we look at
each company, and how we make sure nothing from the future leaks into the past.

| Chunk | What happens |
|---|---|
| [01-what-counts-as-failure.md](01-what-counts-as-failure.md) | Insolvency vs a tidy closure (competing risks), and the solvent-liquidation trap |
| [02-landmarks-and-point-in-time.md](02-landmarks-and-point-in-time.md) | Eight observation dates, and the one rule that prevents leakage |
| [03-sampling-and-weights.md](03-sampling-and-weights.md) | 4–5 million companies per date → ~25k rows, without biasing the numbers |

Decisions are recorded in [ADR 0002](../../docs/adr/0002-events-competing-risks-and-landmarks.md)
and [ADR 0003](../../docs/adr/0003-point-in-time-correctness.md).

## Reproduce this phase
```bash
uv run python -m sentinel.dataset population   # outcomes + cheap features, every company
uv run python -m sentinel.dataset sample
uv run pytest tests/unit/test_labels.py
```
