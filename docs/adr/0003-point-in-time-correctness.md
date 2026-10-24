# ADR 0003: Point-in-time correctness: every feature as it was known at t0

**Status:** accepted · **Date:** 2026-10-24

## Context
A credit model that peeks at the future looks brilliant in testing and fails in use.
Company data is full of traps:
- **Accounts filed after insolvency.** Liquidators sometimes file final accounts, which
  would reveal the outcome.
- **Today's register used for the past.** "Accounts overdue" from the 2026 file says
  nothing reliable about May 2024.
- **The made-up date is not the filing date.** Accounts *for* the year to 31 Dec 2023 may
  have been *filed* in September 2024, months after a May 2024 landmark.
- **Status fields** such as "Liquidation" in a later snapshot are the label itself.

## Decision
1. Every source row carries an `available_from` date:
   - register fields: the snapshot date;
   - an accounts document: the **last day of the month whose archive contains it**, a
     conservative stand-in for the exact filing date;
   - a Gazette notice: its publication date.
2. All joins to a landmark go through one function, `pit_join`, which keeps only rows with
   `available_from <= t0` and, per company, the latest such row. Nothing else in the
   feature code may read a source directly.
3. Register features at `t0` come **only** from the snapshot dated `t0`.
4. **Leakage tests** (`tests/unit/test_pit.py`) build a synthetic company timeline with
   known future events and assert that no feature at `t0` changes when anything after `t0`
   is altered or deleted.

## Consequences
Filing dates are known to the month, not the day, so "days late" carries up to ±30 days of
noise. That error is conservative: a filing never looks available before it really was.
