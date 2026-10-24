# 03: The API, watchlists and migrations

**Files:** `src/sentinel/api/app.py`, `routes.py`, `src/sentinel/portfolio.py`

## Endpoints
| Endpoint | Purpose |
|---|---|
| `GET /v1/companies/search?q=` | find a company by name or number |
| `GET /v1/companies/{n}/score` | PD, band, risk curve, reasons, figures, filing record |
| `GET /v1/companies/{n}/explain` | just the reasons |
| `POST /v1/companies/{n}/memo` | verified credit memo |
| `POST /v1/portfolios` | create a watchlist (optional £ exposure per company); scored in the background |
| `GET /v1/portfolios`, `GET /v1/portfolios/{id}` | list / view, riskiest first, with expected loss |
| `POST /v1/portfolios/{id}/runs` | rescore now |
| `GET /v1/portfolios/{id}/migrations` | who changed band since the last run |
| `GET /v1/model/card`, `/v1/model/report` | headline validation numbers / everything the Model page shows |
| `/health`, `/ready`, `/metrics` | liveness, readiness (503 until a model and store exist), Prometheus |

All `/v1` endpoints need the `X-API-Key` header; the console's server adds it, so the key never
reaches a browser. Each caller (identified by a hash of its key) may make 600 requests a
minute, and 10 memo requests a minute because each memo can mean three LLM calls. Over the
limit, the API answers `429` with a `Retry-After` header (`src/sentinel/api/limits.py`).

## Watchlists and alerts
A credit team uploads its customers (`01234567, 40000` per line). Each run stores every
company's PD and band. Comparing the latest two runs gives **migrations**, and a company
jumping **two or more bands** (e.g. low → high) is an **alert**: the weekly scheduled job
posts these to a Slack/Teams webhook. **Expected loss** = PD × exposure × 70% (a stated
loss-given-default assumption for unsecured trade credit).

**Analogy:** a weather service. One forecast is useful, but what you act on is "this town
moved from yellow to red since yesterday".

## How to run
```bash
uv run poe api
# then open http://localhost:8000/docs
```
