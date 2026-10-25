# Model card: sentinel-pd-12m

Probability that a UK private limited company enters a formal insolvency procedure within
12 months, with a risk band, an insolvency curve to 24 months, reasons, and an optional
LLM-written memo whose numbers are checked. Every figure below comes from `reports/` (see
[RESULTS.md](RESULTS.md)). The independent-style review is in
[validation-report.md](validation-report.md).

| | |
|---|---|
| Owner | model owner (portfolio project; in a bank, a named person) |
| Version | champion `M3_lightgbm`, trained 2026-10-25, data as of register snapshot 2026-10-01 |
| Status | development: not approved for production credit decisions |
| Code | `src/sentinel/models/` (training), `src/sentinel/serving/scorer.py` (live scoring) |

## What it is
| Component | Method | Output |
|---|---|---|
| 12-month PD | LightGBM (Optuna-tuned) on 53 features, then weighted isotonic calibration | `pd_12m` |
| Risk band | Label-conditional conformal thresholds per SIC section (ADR 0005) | low / watch / high / critical |
| Insolvency curve | Cause-specific Cox models, insolvency against solvent exit (competing risks) | probability by 6, 12, 18 and 24 months |
| Reasons | LightGBM TreeSHAP contributions turned into sentences | top 5 drivers and mitigants |
| Credit memo | Groq-hosted open LLM (`gpt-oss-120b`), prompt `memo-v2`, deterministic numeric checker (ADR 0006) | memo with "verified" or "flagged" status |

The 12-month PD and the 12-month point of the curve come from different models (LightGBM,
and Cox). They usually agree to within a few tenths of a percentage point but are not
forced to be equal. The PD is the decision number; the curve shows timing.

## Intended use
- **Early warning** for trade-credit and SME-lending teams: rank a book of UK private
  limited companies, flag movers, and prioritise analyst review.
- **Supporting evidence** in a credit file: the score, its reasons and the filing record.

## Out of scope
- **Consumer credit**, sole traders and partnerships: not in the training population.
- **Large corporates and groups.** Their accounts are usually full, often too large or not
  machine-readable, and the model ranks them least well (AUC 0.71 for full accounts).
- **The sole basis for a lending or credit-limit decision.** Every output supports a human
  decision; the memo says so on every page.
- **Pricing or provisioning without recalibration** to the user's own book. PDs are
  calibrated to the whole UK register, not to a lender's customers.

## Training data
- **Population:** every active private limited company on the Companies House register at
  each landmark (4.5 to 5.2 million), excluding those already insolvent.
- **Landmarks:** train 2021-10, 2022-03, 2022-10; validation 2023-08; test 2024-05 and
  2025-03. Splits are by time only (ADR 0002).
- **Outcome:** the first formal insolvency within 12 months (administration, creditors'
  voluntary liquidation, winding-up order; else an insolvency status on the register).
  93% of events are dated by a Gazette notice. Solvent exits (strike-off, members'
  voluntary liquidation) are a competing event, not a failure.
- **Sample:** 176,694 company-landmarks. All screened firms (a register insolvency status or
  a Gazette signal within 2 years) are kept at 25%, the rest at 0.25%. Weights of 1 ÷ rate
  restore the population in every metric (ADR 0002).
- **Features (53):** register (age, overdue filings, charges, strike-off notice, sector,
  postcode area), filing behaviour over a fixed 3-year window (lateness, gaps, year-end
  changes), Gazette petitions, balance-sheet ratios from the latest iXBRL accounts, and
  Bank Rate. Everything is point-in-time: known on or before the landmark (ADR 0003).
- **No personal data:** no director or officer information is used.

## Performance (out-of-time test, 2024–2025; population 12-month insolvency rate 0.50%)
| Metric | Value |
|---|---|
| AUC | 0.843 (Gini 0.686) |
| Share of 12-month insolvencies in the riskiest 10% / 5% | 52.6% / 35.7% |
| KS | 0.538 |
| PR-AUC | 0.052 (ten times the base rate) |
| Calibration error (ECE) | 0.0005; mean predicted 0.53% against 0.50% observed |
| Failures banded watch or worse | 88.7% (target ≥ 90%) |
| Survivors banded high or critical | 10.3% (design ≤ ~10%) |
| Curve AUC at 6 / 12 / 18 / 24 months | 0.749 / 0.748 / 0.734 / 0.747 (Cox); a boosted rival reaches 0.78–0.81 |
| Predicted against observed insolvency by 24 months | 1.10% vs 0.99% (ignoring solvent exits would say 1.25%) |

### By segment (test AUC)
| Segment | AUC | Failures |
|---|---|---|
| Micro-entity accounts | 0.813 | 4,711 |
| Total exemption full | 0.823 | 5,281 |
| No accounts filed yet | 0.806 | 806 |
| Small | 0.723 | 225 |
| Full | 0.706 | 270 |
| Audit-exempt subsidiary | 0.592 | 79 |
| Sector range (18 SIC sections with ≥ 30 failures) | 0.711 (D, energy) to 0.853 (P, education) | |

Band coverage by sector ranges from 72.1% (A, agriculture: 61 failures) to 98.8% (E,
water and waste). 12 of 18 sections are within 4 points of the 90% target. A, Q (health,
84.1%) and S (other services, 84.0%) are below; D, E and dormant companies are above.

## Explanations
Reasons are the model's own TreeSHAP contributions, filled into fixed sentence templates
with the company's actual values. They cannot contradict the score. They describe the
model, not causes: "late filing raises the risk" is a pattern in the data, not proof that
lateness causes insolvency.

## Credit memo
On 25 randomly drawn active companies with prompt `memo-v2`, all 25 memos were fully
verified (24 on the first draft, 1 after one correction), and all 340 figures were traced to
the fact sheet. Under prompt v1, 17 of 25 were verified. A memo the checker cannot verify is
returned flagged, with its unverifiable sentences highlighted. The checker compares
magnitudes only: it does not verify "rose" against "fell".

## Limitations
1. **31% of companies (population-weighted; 21% of the sample) have no machine-readable
   balance sheet**: paper or PDF filings, oversized documents, or no accounts yet. The model falls back on filing and
   register behaviour, which is weaker for larger companies.
2. **Coverage of the risk bands slipped to 88.7%** on test, against 90% designed, and to
   72.1% in agriculture. The guarantee assumes the future resembles the calibration year.
3. **Seven per cent of insolvency dates are estimated** as the midpoint between two register
   snapshots, up to 10 months apart. This blurs timing but not the 12-month label in most
   cases.
4. **Gazette notices without a company number** (36% of petitions) are matched by exact
   normalised name, and only when the name is unique. Some petitions are missed.
5. **Regime.** Training starts in October 2021, after the COVID restrictions on winding-up
   petitions. A new shock (for example a sharp rate rise) may shift calibration first; the
   monthly backtest watches for it.
6. **Training and serving use the same feature code**, but the live score uses the latest
   register snapshot and a company's latest accounts, while training saw snapshots up to
   10 months apart.
7. **Single developer, self-validated.** The validation report is structured like an
   independent review, but it is not one.

## Ethical considerations
- **Self-fulfilling risk.** Cutting credit because of a high score can itself push a firm
  towards insolvency. The intended response to a high band is a review, not an automatic
  withdrawal.
- **Small and young firms** score higher partly because they fail more often. A lender
  should check outcomes by segment before using bands for limits.
- **Public data, no personal data.** The register and Gazette are public records. No
  director-level information is used; the memo prompt contains only company-level facts.

## Monitoring and change
Thresholds, owners and actions are in [monitoring-plan.md](monitoring-plan.md):
- monthly drift (PSI) and backtest (Gini, calibration ratio, band coverage);
- live latency, band mix and memo faithfulness in Prometheus.

A retrained model replaces the champion only if test ECE ≤ 0.01 and its AUC is no more than
0.005 below the current champion's (`promotion_decision` in `models/train.py`).
