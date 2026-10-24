# Monitoring plan (in the spirit of PRA SS1/23, principle 5)

What is watched, how often, the thresholds, and what happens when one is crossed. Owners are
roles; in a bank they would be named people.

| What | How | Frequency | Threshold | Action | Owner |
|---|---|---|---|---|---|
| Service up | Prometheus `up{job="sentinel-api"}` | 15 s | down 2 min | page; check ECS task and `/ready` | platform |
| Scoring latency | `sentinel_score_seconds` p95 | continuous | > 2 s for 15 min | check Companies House reachability, serving store present | platform |
| Band mix | share of scores banded *critical* | 6 h | > 15% for 1 h | likely a data fault (bad serving refresh): roll back the store | model owner |
| Memo faithfulness | flagged memos / all memos | daily | > 5% | review prompt or model; disable memos if persistent | model owner |
| Feature drift | PSI per feature, train vs latest landmark (`monitor` flow) | monthly | any PSI > 0.25; watch at 0.10 | investigate source change (taxonomy, register format) or genuine shift | model owner |
| Discrimination | Gini on each matured landmark (`backtest`) | monthly, as outcomes mature | > 5 points below validation | model review; retrain candidate | model validation |
| Calibration | mean predicted PD vs observed 12-month rate per landmark | monthly | ratio outside 0.67–1.5 | recalibrate on the latest matured landmark | model validation |
| Conformal coverage | share of failures banded watch-or-worse | monthly | < 85% overall or < 80% in a sector | refit thresholds on the latest matured landmark | model validation |
| Data freshness | serving store `as_of` (`/ready`) | daily | older than 45 days | the monthly ingest/serving schedule failed: re-run | platform |
| Label sources | share of events matched to a Gazette notice | each dataset build | falls > 10 points | Gazette feed or matching changed: check the harvester | data owner |

## Retraining policy
Retraining is **deliberate**, not automatic: `python -m sentinel.flows train` is run by a
person when the backtest or drift thresholds above are breached, or yearly. A new model is
promoted only if it passes the promotion gate (`models/train.py`): calibration ECE ≤ 0.01
and test AUC no worse than the champion's − 0.005, with the comparison report committed.
