# Phase 00: The big picture ("will this small business fail, and when?")

## The problem
A UK supplier sells £40,000 of goods on 60-day credit to a small company. If that customer
goes into liquidation next month, the supplier joins the queue of unsecured creditors and
usually recovers pennies in the pound. Banks, invoice-finance firms, trade-credit insurers and
ordinary suppliers all face the same question every day: **how likely is this small business
to become insolvent, and how soon?**

UK company insolvencies have stayed high since 2022 (energy costs, interest rates, the end of
COVID support), at roughly 2,000 a month. Yet most small companies have **no credit rating**,
and the paid bureau scores are black boxes that are costly and slow to react.

## The surprising part: the evidence is public
Every UK company must file with **Companies House**, and all of it is free to download:
- its **accounts** every year (for small firms, mostly a balance sheet);
- *when* it filed them, and whether it was late;
- its status, registered address, industry code, and how many loans are secured on its assets.

And when a company does become insolvent, the appointment of a liquidator or administrator
must be published in **The Gazette**, the UK's official public record.

So we can look back in time: take the register as it stood on, say, 1 May 2024, describe
every company using only what was known that day, and then check in the Gazette which of
them became insolvent over the following months. That gives us millions of real, labelled
examples without paying for any data.

## What we're building
**Sentinel-SME**, an early-warning system for small-company insolvency:

1. **A risk score with a time dimension.** Not just "8% chance of insolvency in the next
   year", but *when* the risk peaks, so a credit team can set review dates and loan terms.
2. **Two ways a company can leave.** A company can become insolvent (a credit loss) or be
   closed down voluntarily and struck off (usually *not* a loss). Treating these as different
   outcomes ("competing risks") stops the model confusing a tidy retirement with a failure.
3. **Reasons a credit committee can defend**, such as "accounts filed 94 days late" or "net
   liabilities of £120k", from a glass-box model, compared honestly with a more accurate
   black-box one.
4. **Uncertainty you can rely on.** Risk bands with a guaranteed coverage rate (conformal
   prediction), and probabilities that mean what they say (calibration).
5. **A credit memo written by an LLM that cannot invent numbers.** A deterministic checker
   verifies every figure in the memo against the model's evidence before anyone sees it.
6. **The paperwork a bank's model-risk team expects** (the PRA's SS1/23): model card,
   validation report and monitoring plan.

## Who would use it
Credit analysts at SME lenders, invoice-finance and asset-finance companies, trade-credit
insurers, and finance teams at suppliers deciding credit limits for their business customers.

## What "done" looks like
- A data pipeline built only on free public sources, rebuilt from scratch by one command.
- Models evaluated **out of time**: trained on 2021–2022, tested on 2024–2025, as they
  would be used in real life.
- An API and a web console: look up a company, see its risk curve and reasons, generate a
  verified memo, and upload a watchlist.
- Everything runs on a laptop CPU with Docker; cloud deployment files (AWS, Terraform) are
  written and validated but not applied.

## What it is *not*
Not a replacement for full bureau data (it has no payment records or court judgments, which
aren't free), not for consumer credit, and never the sole basis for a lending decision.
