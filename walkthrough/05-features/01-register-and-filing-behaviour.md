# 01: Register and filing behaviour (what a company *does*, not just what it reports)

**Files:** `src/sentinel/features/register.py`, `filing.py`, `gazette.py`

## What it is
For a small company, *how* it deals with Companies House often says more than its numbers.
Directors of struggling firms file late, push their year-end back, and stop answering
letters. These signals exist for **every** company, including the third with no
machine-readable accounts.

| Group | Examples | Source |
|---|---|---|
| Register (the snapshot at t0) | accounts overdue (days), confirmation statement overdue, company age, outstanding charges (secured loans), SIC section, postcode area, strike-off proposed, name changed in the last year | register snapshot |
| Changes since the previous snapshot | registered office moved, new charges registered, accounting year-end moved | two snapshots |
| Filing behaviour | days since last filing, was the last filing late (and by how much), late filings in 3 years, irregular accounting period, size of the last document | accounts index |
| Gazette | winding-up petitions in the last 12 months / ever, dismissed petitions | Gazette |
| Macro | Bank Rate and its change over 12 months (used in an ablation) | Bank of England |

## Why these signals work
- **Late filing** costs a penalty, so a company that files late usually has a reason: an
  accountant who hasn't been paid, or directors who have stopped caring.
- **A longer accounting period** (year-end pushed back) delays bad news by up to six months.
- **A new charge** means a lender wanted security: sometimes growth, often pressure.
- **A winding-up petition** is a creditor going to court. Many are paid off, but many end in
  liquidation within months.

**Analogy:** a doctor learns as much from *how* a patient answers ("I'll book that check-up
next month…") as from the blood test.

## A detail that mattered: "late" is judged by month
We only know which *month* a filing arrived in. Comparing day counts ("more than 274 days
after year-end") wrongly flagged companies with a 31 March year-end that filed in December
(on time). The rule now compares months: late means filed in a month *after* the month
containing the deadline (9 months after the year-end).

## How to run
```bash
uv run pytest tests/unit/test_features.py -v
```
