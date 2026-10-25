# ADR 0002: What counts as insolvency, the competing event, and when we observe

**Status:** accepted · **Date:** 2026-10-24

## Event of interest (cause 1): formal insolvency
The **earliest** of these for the company, after the observation date:
- a Gazette notice of appointment of administrators, or an administration order;
- a Gazette notice of appointment of liquidators in a **creditors'** voluntary liquidation;
- a Gazette winding-up order (compulsory liquidation);
- or, where no Gazette notice matched, a register snapshot showing an insolvency status
  (Liquidation, In Administration, Voluntary Arrangement, Receivership…). The date is then
  the midpoint between the last snapshot without that status and the first one with it.
  This also catches receiverships: their Gazette categories held 13 notices in 8 years, so
  they are not harvested (`configs/sources.yaml`).

A register "Liquidation" status is ambiguous: it covers solvent members' liquidations too.
It counts as insolvency only when no members' voluntary liquidation (MVL) notice explains
it. "Live but Receiver Manager on at least one charge" is not an event: a receiver holds one
charged asset, and the company itself trades on.

Gazette notices are matched to companies by company number. Where the notice has none
(about 4% of event notices, 36% of petitions), they are matched by normalised company name
against the register snapshot, but only when that name is unique.

**Not events:** winding-up *petitions*. A petition is a creditor's demand, often dismissed
or paid, so it becomes a **feature** (known before the observation date), never a label.

## Competing event (cause 2): solvent exit
Either of these, with no insolvency event before it:
- the company leaves the register (absent from a later snapshot, or status Dissolved). This
  is usually a voluntary strike-off: owners closing a company, not a credit loss. Its date is
  the midpoint of the snapshot interval in which it disappeared;
- a Gazette notice appointing liquidators in a **members'** voluntary liquidation (a solvent
  wind-down, where directors have sworn the company can pay its debts in full).

Modelling this separately stops "retired" being learned as "failed", and stops the
insolvency risk of firms likely to close quietly from being overstated. If both causes fall
on the same day, insolvency wins.

## Censoring
Still on the register and not insolvent at the end of follow-up, **2026-10-01** (the latest
snapshot). Insolvency notices after that date are ignored, so both causes share one cut-off.

## Observation points (landmarks)
Each **register snapshot date** from 2021-10-01 to 2025-03-01 is a landmark `t0`. At each
landmark, the population is private limited companies with status Active (including
"Active - Proposal to Strike off") and no earlier insolvency event. Every feature must be
known **on or before** `t0` (ADR 0003).

| Use | Landmarks |
|---|---|
| Train | 2021-10-01, 2022-03-01, 2022-10-12 |
| Validate (tuning, calibration, conformal) | 2023-08-01 |
| Test (out of time) | 2024-05-01, 2025-03-01 |

The same company can appear at several landmarks; all splits are by time, and no test
landmark shares a period with training.

**Why not 2020-05 and 2021-02 (amended 2026-10-25).** They were landmarks in the first
build. Monitoring then flagged two features with large train-to-test drift, and both turned
out to be data artefacts of those two snapshots, not real change:
- the accounts index starts in May 2018, so those landmarks could see only 2–2.75 years of
  filing history, against 3+ years later (late filings in the last 3 years averaged 0.08
  per company at 2020-05, and about 0.37 from 2021-10);
- Companies House's files before mid-2021 left micro-entity accounts **blank**. We now read
  blank as micro entity: 1.2 million blanks in 2020-05, none from 2021-10, when 1.36
  million "MICRO ENTITY" appear.

Every filing feature now uses one 3-year window, at every landmark and when serving, and
the first landmark is the first one that can see 3 full years. Both snapshots are still
used to date exits and as the "previous snapshot" for register-change features.

## Regime note: COVID insolvency restrictions
The Corporate Insolvency and Governance Act 2020 restricted winding-up petitions until
30 September 2021. The first landmark, 2021-10-01, falls the day after. Its 12-month
outcome window still covers the rebound in compulsory liquidations as restrictions ended.
Results are reported per landmark, and macro covariates (Bank Rate) give the model a way to
tell regimes apart.

## Sampling
Every company is cheap to describe from register, filing and Gazette data, but financial
features need one document fetch each (~1.4 s). Per landmark, **all** companies with an
insolvency within the outcome window are kept (cases), plus a random sample of the rest
(controls). Each row carries an inverse-probability **weight**, so base rates, calibration
and metrics are computed for the population, not the sample. The rates are in
`configs/sample.yaml` and are reported with every result.
