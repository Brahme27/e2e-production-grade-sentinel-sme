# 02: Landmarks and point-in-time correctness

**Files:** `src/sentinel/features/pit.py`, `src/sentinel/dataset.py` · **Tests:** `tests/unit/test_labels.py`

## What it is
A **landmark** is a date on which we "stand" and look at every active company, using only
what was known that day, then watch what happens over the next two years. We use the six
register-snapshot dates from October 2021 to March 2025:

| Use | Landmarks | Why |
|---|---|---|
| Train | 2021-10, 2022-03, 2022-10 | learn the patterns |
| Validate | 2023-08 | choose the model, calibrate, set band thresholds |
| Test | 2024-05, 2025-03 | judge it on years it has never seen (**out of time**) |

Splitting by *time*, not at random, is how the model will be used: trained on the past,
scoring the future.

### Two landmarks we dropped, and why
May 2020 and February 2021 were landmarks in the first build. Then the drift monitor
(phase 11) flagged two features, and both were data artefacts rather than real drift:
- **Filing history.** The accounts index only goes back to May 2018. At the May 2020
  landmark a company could show at most 2 years of filings, so it looked like a firm that
  rarely files or is rarely late. Every filing feature now looks back exactly 3 years, at
  every landmark and when serving live. The first landmark that can see 3 full years is
  October 2021.
- **Accounts type.** Companies House's older files left "micro entity" blank. 1.2 million
  blanks in 2020 became 1.36 million "MICRO ENTITY" from late 2021. Blank is now read as
  micro entity.

**Analogy:** comparing this year's exam marks with a year when half the papers were lost.
The "drop" in marks is the missing papers, not the students.

## The one rule: available_from ≤ t0
Every piece of data carries the date the outside world could first have known it:
- a register field: the snapshot date;
- an accounts filing: the **end of the month** it was filed (we only know the month);
- a Gazette notice: its publication date.

Every feature goes through one function, `pit_latest` / `pit_window`, which keeps only rows
with `available_from <= t0`. Nothing else may read a source directly.

**Analogy:** a historian writing about 1990 must not use a newspaper from 1995, however
relevant it is.

## Traps this prevents
- **Accounts filed after the insolvency:** liquidators sometimes file final accounts; using
  them would reveal the answer.
- **Today's register for the past:** "accounts overdue" must come from the snapshot dated
  t0, not the latest one.
- **Year-end ≠ filing date:** accounts for December 2023 may be filed in September 2024, after
  a May 2024 landmark. The *year-end* is old, but the *knowledge* is new.

## How we know it works
A leakage test builds a company history, then **rewrites and deletes everything after t0**,
and checks the features at t0 do not change by a single value.

## How to run
```bash
uv run pytest tests/unit/test_labels.py -k pit -v
```
