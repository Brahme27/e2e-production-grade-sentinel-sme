# Validation report: sentinel-pd-12m

Structured like an independent model validation under the PRA's SS1/23 (model risk
management principles for banks). **It is a self-review by the model's developer, not an
independent validation.** It records what was tested, what was found, what was fixed, and
what remains open. All figures come from `reports/` at commit time; the model is described
in [model-card.md](model-card.md).

## 1. Summary opinion
**Fit for its intended use as an early-warning and triage tool, with conditions. Not
validated for automated credit decisions or for pricing.**

- **Discrimination is strong and stable out of time.** Test AUC is 0.843 (Gini 0.686), and
  the riskiest 10% of companies hold 52.6% of the next year's insolvencies. Gini moves by
  at most 0.03 from validation to test.
- **Calibration holds at the population level.** Predicted and observed 12-month rates
  differ by 5–8% relative on the test landmarks. The top risk decile over-predicts by
  about 16% relative (3.02% predicted, 2.61% observed).
- **The risk bands fall just short of their design guarantee** (88.7% of failures flagged,
  against 90%). One sector, agriculture, is at 72.1%.
- **Development and code review found and fixed seventeen defects** (section 8). Five of them would have
  corrupted reported results had they shipped.

**Conditions of use:**
1. Use bands to route reviews, not to set limits automatically.
2. Exclude large corporates and groups.
3. Recalibrate on the user's own book before using PDs for pricing or provisions.
4. Run the monthly backtest and act on its alerts (monitoring plan).

## 2. Scope
| Item | Covered |
|---|---|
| 12-month PD (LightGBM + isotonic calibration) | yes |
| Risk bands (conformal) | yes |
| Insolvency curve (cause-specific Cox) | yes |
| Reasons (TreeSHAP sentences) | design review only |
| Credit memo (LLM + numeric checker) | yes, on a sample of 25 |
| Serving path (API, live document fetch) | end-to-end and load tests |
| Infrastructure (Terraform) | validated, not applied |

## 3. Conceptual soundness
| Choice | Assessment |
|---|---|
| **Landmark design.** Six register snapshots as observation dates; every feature known on or before the date (ADR 0002, 0003) | Sound. Mirrors how the model is used: today's data, next year's outcome. Point-in-time joins go through one module (`features/pit.py`), and unit tests check that a filing published after t0 is invisible. |
| **Competing risks.** Solvent exits (strike-off, members' liquidation) are a separate cause, not "survived" | Sound and material. Treating exits as censoring overstates 24-month insolvency: 1.25% predicted against 0.99% observed, compared with 1.10% under competing risks. |
| **Case-control sample with inverse-probability weights** | Sound. The weights recover the register population at each landmark (4.5 to 5.2 million). All metrics are weighted. Models train on the enriched sample and are calibrated afterwards on the validation landmark. |
| **Champion chosen on validation, never on test** | Sound. LightGBM was best on validation (AUC 0.855) and on test (0.843). The ranking of the five candidates is the same on both. |
| **Label-conditional conformal bands** (ADR 0005) | Appropriate for a rare event: a plain 90% prediction set would almost always be "won't fail". The guarantee needs the future to resemble the calibration year, which section 5 shows holds only approximately. |
| **Gradient boosting for the PD** | Justified by benchmarking (section 6). A glass-box EBM is within 0.009 AUC and is a credible alternative if a committee requires full transparency. |
| **Deterministic memo checker, not a second LLM** (ADR 0006) | Sound: reproducible and auditable. The limitation: it checks magnitudes and dates, not direction words ("rose" against "fell"). |

## 4. Data quality
### Sources
- **Companies House register:** 11 monthly snapshots, 2020-05 to 2026-10. Older ones are
  Internet Archive copies of the official files.
- **Accounts:** the index of 101 monthly accounts archives (2018-05 to 2026-09), with about
  160,000 iXBRL documents fetched by HTTP range request and parsed.
- **Gazette:** 272,102 insolvency notices, 94% of them carrying a company number, harvested
  at the Gazette's requested 10-second crawl delay.
- **Bank of England:** Bank Rate.

### Checks and outcomes
| Check | Result |
|---|---|
| Population per landmark against published register size | 4.5 to 5.2 m active private limited companies, consistent with Companies House totals |
| Base rate against Insolvency Service company insolvency rates | 0.49–0.55% a year from 2021-10 (about 50 per 10,000), consistent |
| Event dating | 93% of insolvencies dated by a Gazette notice; 7% by register-snapshot midpoint |
| Register "Liquidation" ambiguity | Members' (solvent) liquidations carry the same status. 76,490 MVL notices were harvested so they count as solvent exits, not failures |
| Accounts coverage | 79% of sampled company-landmarks have a parsed balance sheet (69% population-weighted) |
| Parser correctness | Tests parse 10 real filings, from dormant to full accounts, and check three accounting identities for both years (net current assets, total assets less current liabilities, equity = net assets). These checks run in tests, not on every document in production |
| Time-varying source formats | Two artefacts found by drift monitoring (finding F1) |

## 5. Outcome analysis
### Discrimination and calibration by landmark
| Landmark | Split | Gini | Predicted rate | Observed rate | Predicted ÷ observed | Failures flagged watch+ |
|---|---|---|---|---|---|---|
| 2021-10-01 | train | 0.843 | 0.45% | 0.50% | 0.90 | 96% |
| 2022-03-01 | train | 0.871 | 0.44% | 0.52% | 0.85 | 96% |
| 2022-10-12 | train | 0.861 | 0.46% | 0.55% | 0.83 | 96% |
| 2023-08-01 | valid | 0.712 | 0.55% | 0.55% | 1.00 | 91% |
| 2024-05-01 | test | 0.680 | 0.53% | 0.50% | 1.05 | 88% |
| 2025-03-01 | test | 0.690 | 0.53% | 0.49% | 1.08 | 89% |

- **Gini drops sharply from training to validation** (0.84–0.87 to 0.71), then holds from
  validation to test (0.68–0.69). The training figures are in-sample; the gap shows the
  tuned model fits its training years closely. That's acceptable because selection and
  calibration use validation only, but it argues for stronger regularisation in the next
  tuning search.
- **The calibration ratio is 1.00 on validation and 1.05–1.08 on test,** well inside the
  monitoring band of 0.67–1.5. It is 0.83–0.90 on the training landmarks, because the
  calibrator was fitted on validation.
- **Band coverage falls from 91% on validation to 88–89% on test.** That's mild drift, at
  the edge of the guarantee.

### Segments (test)
- **By accounts type.** Strong for micro-entity (0.813) and total-exemption accounts
  (0.823), the two segments holding 79% of failures. Weak for full accounts (0.706) and
  audit-exempt subsidiaries (0.592). Subsidiaries fail with their group, which the model
  cannot see.
- **By sector.** AUC runs from 0.711 (D, energy, 42 failures) to 0.853 (P, education).
  Band coverage is low in agriculture (A, 72.1%, 61 failures), health (Q, 84.1%) and other
  services (S, 84.0%).

### Survival
| Horizon | Cox AUC | Boosted AUC | Observed | Competing-risks prediction | Single-risk prediction |
|---|---|---|---|---|---|
| 6 months | 0.749 | 0.813 | 0.27% | 0.27% | 0.28% |
| 12 months | 0.748 | 0.801 | 0.50% | 0.53% | 0.56% |
| 18 months | 0.734 | 0.783 | 0.76% | 0.82% | 0.91% |
| 24 months | 0.747 | 0.787 | 0.99% | 1.10% | 1.25% |

The Cox curves rank companies less well than the LightGBM PD (12-month AUC 0.748 against
0.843), but their level tracks the observed incidence. The boosted survival model ranks
better but gives no calibrated curve. **Recommendation:** use the PD for ranking and the
curve only for timing; consider calibrating a boosted model's curve as future work.

## 6. Benchmarking
| Model | Test AUC | Riskiest-10% capture |
|---|---|---|
| B0 rules: negative net worth or overdue accounts | 0.645 | 26.5% |
| B1 Taffler/Altman-style logistic, 5 ratios | 0.698 | 31.6% |
| M1 logistic, all features | 0.800 | 44.7% |
| M2 EBM (glass box) | 0.834 | 52.3% |
| **M3 LightGBM (champion)** | **0.843** | **52.6%** |

The champion more than doubles the capture of the analyst rule. Most of the gain over the
classic ratio model comes from filing behaviour and register signals, not modelling
sophistication: logistic regression on all features already reaches 0.800.

## 7. Sensitivity analysis
| Variation | Test AUC | Riskiest-10% capture | Reading |
|---|---|---|---|
| All features (champion) | 0.843 | 52.6% | |
| Without Gazette petitions | 0.840 | 51.4% | Petitions are a strong but rare and late signal |
| Balance sheet only | 0.780 | 47.6% | The accounts carry most of the ranking power... |
| Register + filing only (no accounts) | 0.792 | 38.7% | ...but without them the model still beats the classic ratios |
| Plus Bank Rate | 0.845 | 52.7% | Macro adds almost nothing within one rate regime |
| Training on 8 landmarks including 2020-05 and 2021-02 (first build, with data artefacts) | 0.845 | 52.9% | Dropping them cost 0.002 AUC and removed both drift alerts (F1) |

## 8. Findings
Severity: **High** = would have corrupted results or broken production; **Medium** =
degraded a component; **Low** = cosmetic or contained.

| # | Finding | Severity | How found | Status |
|---|---|---|---|---|
| F1 | **Two landmarks had too little filing history, and an old blank category.** The 2020-05 and 2021-02 landmarks could see only 2–2.75 years of filings, against 3+ later. Companies House's pre-2021 files left micro-entity accounts blank. Drift PSI was 0.40 (`filings_total`) and 1.40 (`accounts_category`) | High | drift monitor | Fixed: one 3-year window everywhere, first landmark 2021-10, blank read as micro entity |
| F2 | **Training/serving skew.** Live scoring used a company's full filing history; training used 6 years | High | code review prompted by F1 | Fixed: the window is applied inside the shared feature function |
| F3 | **Total assets were 0 when neither fixed nor current assets were tagged** (11% of filings), distorting asset ratios | High | live memo review ("total assets of about £0") | Fixed: parts, else accounting identity, else unknown |
| F4 | **Register "Liquidation" includes solvent members' liquidations**, which would have been counted as insolvencies | High | label audit | Fixed: MVL notices harvested; MVL is a solvent exit |
| F5 | **Watchlist creation failed on Postgres** (foreign-key order). SQLite tests did not enforce foreign keys | High | Docker end-to-end test | Fixed; SQLite now enforces foreign keys and the test fails without the fix |
| F6 | **Cox fit did not converge** on real data (unscaled day counts, weights of ~400) | Medium | first real training run | Fixed: standardised design, constant columns dropped, retry with more shrinkage |
| F7 | **Boosted survival ranked worse than chance with sample weights** (AUC 0.47 against 0.77 without), and took 1.8 hours | Medium | first real training run | Fixed: unweighted on a 10,000-row subsample (6 minutes) |
| F8 | **LLM read exact pounds as thousands** (net assets £327 written as "£327k"). With prompt v1, 17 of 25 memos verified | Medium | memo evaluation (the checker caught every case) | Fixed: with prompt v2, 25 of 25 memos verify and 340 of 340 figures are traced |
| F9 | **Checker missed common LLM wording**: "31 Mar 2025", typographic spaces, "down 8%" against "−8%", "3.67 times" | Medium | memo evaluation | Fixed, with tests |
| F10 | **Gazette harvest robustness.** A reboot left an empty cached page, and the CDN served a cached empty page for one window | Low | harvest failures | Fixed: durable cache writes; the window is re-requested in halves |
| F11 | **Prefect 3.8 incompatible with FastAPI ≥ 0.151**; drift HTML failed on empty columns | Low | first monitoring run | Fixed |
| F12 | **An old model bundle could be served against new feature code.** If the promotion gate kept it, every score would fail | High | code review | Fixed: bundles carry a schema version; training replaces an incompatible one and the API refuses it (`/ready` 503) |
| F13 | **Rate-limit bypass.** With no API key configured, a made-up `X-API-Key` per request opened a fresh bucket | Medium | code review | Fixed: buckets by client address unless keys are enforced; idle callers forgotten |
| F14 | **Checker accepted any sheet number as a ratio** ("12×") after F9's "times" change | Medium | code review | Fixed: only "N times" may restate a count; the memo evaluation was re-run under the stricter rule |
| F15 | **Accounts amended inside the 3-year window** looked like new filings | Low | code review | Fixed: de-duplicate over all known filings first |
| F16 | **A comment claimed weight rescaling leaves Cox coefficients unchanged.** It doesn't: it sets the ridge penalty's strength | Low | code review | Fixed: comment corrected; the behaviour was the validated one |
| F17 | **Robustness gaps.** Drift JSON lost if the HTML report failed; non-atomic serving-store swap; one dissolved company aborted the memo evaluation | Low | code review | Fixed |
| O1 | **Band coverage 88.7% against 90%**; agriculture 72.1% | Medium | test | **Open.** Monitor monthly; refit thresholds on the latest matured landmark if coverage falls below 85% |
| O2 | **Weak ranking for full accounts and subsidiaries** | Medium | segment analysis | **Open.** Out of scope in the model card |
| O3 | **Top-decile over-prediction**, about 16% relative | Low | calibration bins | **Open.** Within tolerance; recheck after the next recalibration |
| O4 | **No independent validation** | Medium | process | **Open.** Required before any production use |

## 9. Compensating controls
- **Human review.** Bands route cases to analysts; no automatic decision is made.
- **Memo safety.** Memos are flagged, not hidden, when a figure cannot be traced. The memo
  can be switched off without affecting scoring.
- **Promotion gate.** A retrained model ships only if ECE ≤ 0.01 and its AUC is within 0.005
  of the champion's.
- **Monitoring.** Monthly drift, Gini, calibration and coverage backtests, plus live
  alerts on latency, band mix and memo faithfulness ([monitoring-plan.md](monitoring-plan.md)).

## 10. Operational tests
| Test | Result |
|---|---|
| Unit and integration tests | pass, 88% line coverage (gate 80%) |
| Docker stack end to end (Playwright: search, score, memo, watchlist, model page) | 4 of 4 pass against real data |
| Load, one stream, warm | p50 79 ms, p95 110 ms (target p95 < 150 ms) |
| Load, one stream, first look-up (live document fetch) | p50 102 ms, p95 180 ms |
| Load, 8 concurrent, warm | 18 requests/s per worker; p95 546 ms (queueing; scale with more tasks) |
| Prometheus | API target up; 4 alert rules loaded |
