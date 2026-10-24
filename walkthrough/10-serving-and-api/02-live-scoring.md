# 02: Live scoring

**File:** `src/sentinel/serving/scorer.py` · **Tests:** `tests/unit/test_serving.py`

## What happens when you look up a company
1. **Look up** its rows in the serving store (latest register row, the one before, its
   filing history, any Gazette notices).
2. **Build features** as of the store's date, using the training feature functions.
3. **Fetch its latest accounts**: the filing's byte offset is in the index, so one HTTP range
   request (~8 KB) to Companies House gets the document. It is parsed and cached on disk; the
   next lookup is instant. If the fetch fails, the company is still scored, just without a
   balance sheet, and the response says so.
4. **Score:** model → calibrated 12-month PD → conformal band for its sector → cumulative
   insolvency incidence at 6/12/18/24 months (the competing-risks curve) → reason codes.
5. Return everything, plus a **fact sheet** the memo writer may quote.

**Analogy:** a receptionist who pulls your file, phones the lab for your latest results if
they're not in the file yet, then hands the doctor one page.

## Why live, rather than a pre-scored list
Any UK company can be scored, not just a demo sample, and a filing made yesterday is used
today. The cost is a ~1 s document fetch the first time a company is seen.

## How to run
```bash
curl -H "X-API-Key: $SENTINEL_API_KEY" http://localhost:8000/v1/companies/01234567/score
```
