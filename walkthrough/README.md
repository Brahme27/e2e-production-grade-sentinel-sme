# The Sentinel-SME Walkthrough

Read in order. Each folder is a phase; each file is one chunk, answering:
**What · Why · How it works · Tech & why · How to run · What you should see.**

| # | Phase | In one sentence |
|---|---|---|
| 00 | [The big picture](00-big-picture/README.md) | Predicting whether, and when, a UK small business becomes insolvent, from free public data |
| 01 | [Environment setup](01-environment-setup/README.md) | uv, settings, logging, quality tools, tests, pre-commit, CI (from the template) |
| 02 | [Data sources](02-data-sources/README.md) | Register snapshots, accounts indexes and Gazette notices, all free, downloaded politely |
| 03 | [Parsing accounts](03-parsing-accounts/README.md) | iXBRL web pages become balance-sheet figures, checked by accounting identities |
| 04 | [Labels and time](04-labels-and-time/README.md) | What counts as failure, observation dates, no peeking at the future, weighted sampling |
| 05 | [Features](05-features/README.md) | Filing behaviour, register changes, petitions and balance-sheet ratios, built on a laptop |
| 06 | [Models](06-models/README.md) | From a junior analyst's rule to a tuned model, judged on years it never saw |
| 07 | [Survival](07-survival/README.md) | When, not just if: competing risks of insolvency vs a tidy closure |
| 08 | [Trust](08-trust/README.md) | Calibrated probabilities and risk bands with a coverage guarantee |
| 09 | [Explanations and memo](09-explanations-and-memo/README.md) | Reason codes, and an LLM memo whose every number is checked |
| 10 | [Serving and API](10-serving-and-api/README.md) | Score any UK company live, watchlists, migrations |
| 11 | [MLOps](11-mlops/README.md) | Schedules, drift, backtests, alerts, the promotion gate |
| 12 | [Console](12-console/README.md) | The Next.js app a credit analyst uses |
| 13 | [Docker](13-docker/README.md) | The whole stack on one laptop |
| 14 | [Cloud and CI](14-cloud-and-ci/README.md) | AWS with Terraform (validated, not applied) and GitHub Actions |
| 15 | [Results](15-results/README.md) | What the model achieved, where it is weak, what next |
