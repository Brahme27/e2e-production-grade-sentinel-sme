# 02: Monitoring the model and the service

**Files:** `src/sentinel/monitoring/drift.py`, `backtest.py`, `deploy/monitoring/*`

## Three kinds of watching
| Kind | Question | Tool |
|---|---|---|
| **Data drift** | Do companies today look like the ones the model learned from? | PSI per feature (alert > 0.25) + an Evidently HTML report |
| **Realised performance** | Now that outcomes are known, did the model rank and calibrate well? | backtest per matured landmark: Gini, predicted vs observed rate, share of failures banded watch-or-worse |
| **Service health** | Is it up, fast, and behaving normally? | Prometheus metrics + alert rules, Grafana dashboard |

## PSI in one paragraph
Split a feature's training values into 10 equal-sized bins, then see what share of today's
companies falls in each. PSI adds up how far those shares moved. Below 0.10 is stable, and
above 0.25 means "investigate". Missing values get their own bin, because a jump in
*missingness* (e.g. Companies House changing a file format) is exactly the kind of drift
that breaks models silently.

## Why sampling weights matter here too
The training sample over-represents failing companies. Both drift samples are re-drawn *by
weight* so they look like the real population; otherwise "drift" would just mean "fewer
insolvent companies in this sample".

## Service alerts (Prometheus)
- scoring p95 > 2 s (Companies House slow, or the store missing);
- more than 15% of scores banded *critical* (almost certainly a data fault, not a sudden
  wave of failures);
- more than 5% of memos flagged by the numeric checker;
- API not scraped for 2 minutes.

**Analogy:** a pilot watches the instruments (service), the weather ahead (drift), and checks
after landing whether the forecast was right (backtest).

## How to run
```bash
uv run python -m sentinel.flows monitor
docker compose --profile monitoring up -d   # Grafana on http://localhost:3001
```
