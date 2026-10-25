# Phase 15: Results ("what it achieved, where it is weak, what next")

**Files:** `docs/RESULTS.md` (generated), `reports/*.json`, `docs/model-card.md`,
`docs/validation-report.md`

Every number here was produced by code and is regenerated with `uv run poe results`. None
was typed in by hand.

## The headline
Trained on 2021–22, tested on 2024–25 (years it never saw), on the whole UK register:

| | |
|---|---|
| Ranking (AUC) | **0.843**: pick a company that failed and one that didn't, and the model ranks the failure riskier 84% of the time |
| Riskiest 10% of companies | hold **53%** of the next year's insolvencies (a junior analyst's rule: 27%) |
| Calibration | predicted 0.53% a year, observed 0.50%; average error 0.05 percentage points |
| Risk bands | flag 89% of future failures as *watch* or worse (88.7%), while flagging ~10% of survivors *high* |
| When, not just if | predicted insolvency by 24 months 1.10%, observed 0.99%; ignoring solvent closures would have said 1.25% |
| Credit memos | 25 of 25 fully verified; all 340 figures traced to the evidence |
| Speed | 110 ms (p95) to rescore a company; 180 ms for a first look-up that fetches its accounts live |

## The ladder: is the fancy model worth it?
| Model | Test AUC | Riskiest-10% capture |
|---|---|---|
| Rules (negative net worth or overdue) | 0.645 | 27% |
| Classic Taffler/Altman ratios | 0.698 | 32% |
| Logistic regression, all features | 0.800 | 45% |
| EBM (glass box) | 0.834 | 52% |
| **LightGBM (champion)** | **0.843** | **53%** |

The biggest jump is from *what* the model knows (filing behaviour, register signals),
not *how clever* it is. Logistic regression with the right features already beats the
classic ratios by 0.10 AUC. The glass-box EBM is within 0.009 of LightGBM. A credit
committee that wants to read every curve gives up very little.

## Projected business impact (assumptions stated)
A trade-credit book of **10,000 SME customers**, average exposure **£40,000**, the test
years' insolvency rate of **0.50%**, loss given default **70%**. Each year, analysts
review the riskiest 10% (1,000 firms) and halve their credit limits:

```
failures caught   = 52.6% × 0.50% × 10,000                 ≈ 26 a year
loss avoided      = 26.2 × £40,000 × 70% × 50% limit cut   ≈ £370,000 a year
review workload   = 1,000 reviews ÷ 26 failures caught     ≈ 38 reviews per failure caught
```

The cost is the workload: 37 of every 38 flagged customers would not have failed that year.
That's why the bands route reviews instead of cutting limits automatically. This is a
projection from measured capture and base rates, not an observed saving.

## What went wrong, and what it taught us
The validation report lists seventeen defects found and fixed, six of them by a code review at the end. The instructive ones:
- **The drift monitor found two data bugs** before anyone looked at a metric: an old
  Companies House format and a truncated filing history (phase 11).
- **An LLM writing "£327k" for £327**, caught by the numeric checker every time, and fixed
  with one line of prompt (phase 09).
- **A database bug only Postgres could see.** SQLite ignores foreign keys by default, so
  every test passed until the Docker end-to-end run. Tests now enforce them.
- **"Total assets of about £0"** in a memo exposed a feature bug affecting 11% of filings.

## Where it is weak
- **Large companies' full accounts** (AUC 0.71) and **subsidiaries** (0.59): subsidiaries
  fail with their group, which the model cannot see.
- **Agriculture**: band coverage of 72.1% (only 61 failures to learn from).
- **31% of companies** have no machine-readable balance sheet. The score then rests on
  filing behaviour.
- **Risk bands are just under target** (88.7% against 90%) on the test years.

## What next
1. Refit band thresholds on the latest matured landmark (2024-05) and recheck coverage.
2. Use the boosted survival model (AUC 0.80 at 12 months, against Cox 0.75) for ranking
   over time, with a calibration step for its curves.
3. Add group structure (persons with significant control, parent companies) for
   subsidiaries.
4. Seek an independent validation before any production use.

## How to run
```bash
uv run poe results                   # regenerate docs/RESULTS.md from reports/
uv run python -m sentinel.memo.evaluate -n 25
uv run python -m sentinel.loadgen -n 200 -c 8 --api-key "$SENTINEL_API_KEY"
```
