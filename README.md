# Sentinel-SME: UK small-business insolvency early warning

[![ci](https://github.com/Brahme27/sentinel-sme/actions/workflows/ci.yml/badge.svg)](../../actions)
![python](https://img.shields.io/badge/python-3.12-blue) ![coverage](https://img.shields.io/badge/coverage-88%25-brightgreen)

**Score any UK private limited company for the chance it becomes insolvent in the next 12
months, and see *when* the risk peaks, *why*, and a credit memo whose every number is
checked. It's built entirely on free public data: the Companies House register, filed
accounts, and insolvency notices in The Gazette.**

Trained on 2021–22 and tested on 2024–25 (years it never saw) across all ~5 million active
companies. It ships as a FastAPI service, a Next.js credit console, Prefect schedules,
Prometheus/Grafana monitoring, Docker Compose and AWS Terraform (validated, not applied).
Everything runs on a laptop CPU.

> 📖 **New here? Read the build story:** [walkthrough/README.md](walkthrough/README.md) explains
> every step in plain English, from downloading the register to the deployment files.

![A company's risk, reasons, filing record and verified memo](docs/screenshots/company.png)

---

## Results (out-of-time test, 2024–2025 landmarks)
All numbers are produced by code (`uv run poe results` → **[docs/RESULTS.md](docs/RESULTS.md)**).

| Metric | Sentinel (LightGBM, calibrated) | EBM (glass box) | Classic ratios | Analyst rule |
|---|---|---|---|---|
| 12-month AUC | **0.843** | 0.834 | 0.698 | 0.645 |
| Insolvencies in the riskiest 10% | **52.6%** | 52.3% | 31.6% | 26.5% |
| Calibration error (ECE) | **0.0005** | 0.0005 | 0.0006 | 0.0011 |

| Other measures | |
|---|---|
| Risk bands: failures flagged *watch* or worse | 88.7% (target 90%) |
| Insolvency by 24 months, predicted vs observed | 1.10% vs 0.99% (competing risks); single-risk method says 1.25% |
| Credit memos fully verified / figures traced | 25 of 25 / 340 of 340 (prompt `memo-v2`) |
| Scoring latency, warm (p95, one stream) | 110 ms; 180 ms for a first look-up that fetches accounts live |

**Projected impact** (assumptions stated): for a trade-credit book of 10,000 SMEs, £40k
average exposure, the measured 0.50% insolvency rate and 70% loss given default, reviewing
the riskiest 10% and halving their limits avoids about **£370k of expected loss a year**.
The cost is about 38 reviews per failure caught. The derivation is in
[walkthrough/15-results](walkthrough/15-results/README.md).

<details>
<summary>Model page: ladder, calibration, ablations, survival, backtest, drift</summary>

![Model performance page](docs/screenshots/model.png)
</details>

<details>
<summary>Watchlist: a book scored riskiest-first with expected loss</summary>

![Portfolio page](docs/screenshots/portfolio.png)
</details>

## The problem
A supplier selling on 60-day terms, an invoice financier, or a trade-credit insurer needs to
know which small customers are about to fail. UK company insolvencies have run at around
2,000 a month since 2022, yet most small companies have no credit rating. The evidence is
public: every company files its accounts and its filing record with Companies House, and every
insolvency appointment is published in The Gazette. Sentinel-SME turns that record into a
calibrated, explained, monitored early-warning score, with the model-risk paperwork a UK
bank expects under the PRA's SS1/23.

## How it works
```
Companies House register snapshots (11, 2020→2026) ─┐
Companies House accounts archives (index + iXBRL) ──┼─► bronze ─► point-in-time features at
The Gazette insolvency notices (272k)  ─────────────┤             6 landmarks (2021-10 → 2025-03)
Bank of England Bank Rate ──────────────────────────┘             + insolvency / solvent-exit labels
                                                                   │  weighted case-control sample
                                                                   ▼
             ┌──── LightGBM PD ─► isotonic calibration ─► conformal risk bands (per sector)
   gold ─────┼──── cause-specific Cox: insolvency vs solvent exit ─► curve to 24 months
             └──── TreeSHAP reasons ─► LLM memo ─► deterministic numeric checker
                                                                   │
   serving.duckdb (latest register, accounts index, notices) ──────┤ live: fetch latest accounts
                                                                   ▼ by HTTP range request
   FastAPI ◄─ Next.js console · Postgres watchlists · Prefect schedules · Prometheus/Grafana
```

## Key engineering decisions
- **Free data only, politely fetched** ([ADR 0001](docs/adr/0001-public-data-without-api-keys.md)):
  the register comes from Internet Archive snapshots, and only the index of each monthly
  accounts ZIP is read, by HTTP range request. The Gazette's 10-second crawl delay is honoured.
- **Competing risks and landmarks** ([ADR 0002](docs/adr/0002-events-competing-risks-and-landmarks.md)):
  insolvency and solvent closure are different outcomes. Every company is observed at fixed
  dates, and splits are by time only.
- **Point-in-time correctness** ([ADR 0003](docs/adr/0003-point-in-time-correctness.md)): each
  fact carries the date the world could know it. The same feature code runs in training and
  live scoring.
- **No feature store** ([ADR 0004](docs/adr/0004-no-feature-store.md)): features are recomputed
  from a sorted DuckDB file. That's simpler, with no skew.
- **Risk bands with a coverage guarantee** ([ADR 0005](docs/adr/0005-weighted-label-conditional-conformal.md)):
  label-conditional conformal thresholds, weighted, per sector.
- **An LLM that cannot slip numbers past you** ([ADR 0006](docs/adr/0006-deterministic-memo-checker.md)):
  regex extraction and typed matching of every figure, with up to two corrections, otherwise
  the memo is flagged.

## Quickstart
```bash
uv sync
uv run poe check                    # ruff, mypy --strict, pytest (80% coverage gate)

# the data pipeline (all public, no keys; the Gazette harvest takes several hours)
uv run poe ingest                   # register snapshots, accounts indexes, Gazette, Bank Rate
uv run poe dataset                  # population → sample → financials → gold
uv run poe train                    # model ladder, calibration, bands, survival, ablations
uv run python -m sentinel.serving.store
uv run python -m sentinel.flows monitor && uv run poe results

# the stack
cp .env.example .env                # set SENTINEL_API_KEY; SENTINEL_GROQ_API_KEY for memos
docker compose up -d --build        # API :8000, console :3000, Postgres
docker compose --profile monitoring up -d   # Prometheus :9090, Grafana :3001
```
If `data/` is a link Docker cannot follow (a Windows junction), set `SENTINEL_HOST_DATA` to
the real folder. The [runbook](docs/runbook.md) covers schedules, incidents and rollback.

## Evaluation methodology
- **Out of time.** Train on landmarks 2021-10, 2022-03 and 2022-10; choose and calibrate
  on 2023-08; test once on 2024-05 and 2025-03.
- **Population-weighted.** The sample keeps 25% of screened companies and 0.25% of the
  rest, and every metric is weighted back to the ~5 million companies.
- **The champion is picked on validation only.** Ablations reuse the champion's settings
  and switch feature groups on and off.
- **Monitoring as validation.** The drift monitor found two data artefacts in the first build
  (an old Companies House format and truncated filing history). Fixing them cost 0.002 AUC.
  See the [validation report](docs/validation-report.md) for all 17 findings, including six from a final code review.

## Model card and limitations
The **[model card](docs/model-card.md)** gives intended and out-of-scope uses and segment
performance. In short: weak for large companies with full accounts (AUC 0.70) and for
subsidiaries (0.59); 31% of companies have no machine-readable balance sheet; and risk bands
cover 88.7% of failures against a 90% target. It supports, and never replaces, a credit
decision. The [monitoring plan](docs/monitoring-plan.md) lists thresholds and owners.

## Tech stack
| Area | Tools |
|---|---|
| Data | Polars, DuckDB, PyArrow, lxml (iXBRL), httpx with robots.txt and crawl delay |
| Models | LightGBM + Optuna, InterpretML EBM, scikit-learn (logistic, isotonic), lifelines (Cox), scikit-survival |
| LLM | LiteLLM → Groq (`gpt-oss-120b`), disk cache, deterministic checker |
| Serving | FastAPI, SQLAlchemy (SQLite / Postgres), Prometheus client |
| MLOps | Prefect 3, MLflow, Evidently, Prometheus + Grafana |
| Console | Next.js 16, Tailwind, Recharts, Playwright |
| Infra | Docker Compose; Terraform for AWS ECS Fargate, RDS, EFS, S3, EventBridge Scheduler, GitHub OIDC |
| Quality | uv, ruff, mypy --strict, pytest (88% coverage), pre-commit with gitleaks, GitHub Actions with Trivy |

## Roadmap
1. Refit band thresholds on the latest matured landmark and recheck coverage.
2. Calibrated curves from the boosted survival model (it ranks better than Cox: 0.80 vs 0.75).
3. Group structure (parents, persons with significant control) for subsidiaries.
4. Independent validation before any production use.
