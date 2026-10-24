# Phase 03: Parsing accounts ("turning web pages into numbers")

| Chunk | What happens |
|---|---|
| [01-ixbrl-parser.md](01-ixbrl-parser.md) | iXBRL tags → ~20 balance-sheet fields for this year and last, checked by accounting identities |

## Reproduce this phase
```bash
uv run pytest tests/unit/test_parse.py
```
