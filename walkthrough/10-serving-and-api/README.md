# Phase 10: Serving and the API ("score any UK company, live")

| Chunk | What happens |
|---|---|
| [01-the-serving-store.md](01-the-serving-store.md) | One DuckDB file with the latest register, filings and notices, sorted for millisecond lookups |
| [02-live-scoring.md](02-live-scoring.md) | The same feature code as training, applied to one company, plus its latest accounts fetched live |
| [03-api-and-portfolios.md](03-api-and-portfolios.md) | Endpoints, watchlists, band migrations and alerts |

Decision record: [ADR 0004](../../docs/adr/0004-no-feature-store.md).

## Reproduce this phase
```bash
uv run python -m sentinel.serving.store   # build data/serving/serving.duckdb
uv run poe api                             # http://localhost:8000/docs
```
