# Phase 09: Explanations and the credit memo ("why, in words a committee accepts")

| Chunk | What happens |
|---|---|
| [01-reason-codes.md](01-reason-codes.md) | Which facts pushed a company's risk up or down, as plain sentences |
| [02-memo-and-numeric-checker.md](02-memo-and-numeric-checker.md) | An LLM writes the memo; code checks every number before anyone reads it |

Decision record: [ADR 0006](../../docs/adr/0006-deterministic-memo-checker.md).

## Reproduce this phase
```bash
uv run pytest tests/unit/test_memo.py -v
curl -X POST -H "X-API-Key: $SENTINEL_API_KEY" http://localhost:8000/v1/companies/01234567/memo
```
