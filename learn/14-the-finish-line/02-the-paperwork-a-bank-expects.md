[Sentinel-SME guide](../README.md) › Part 14: The finish line

# 14.2 The paperwork a bank expects

In [the last chapter](01-results-and-honest-limits.md) we laid out the results and the weak spots.
In a bank, that alone wouldn't get a model switched on. Banks treat models as a source of risk in
their own right, and they expect specific documents before trusting one. Sentinel-SME writes them,
and writing them turned out to be one of the most useful things we did.

## Model risk, and SS1/23

**Model risk** is the chance of losing money, or making bad decisions, because a model is wrong or
is used for something it wasn't built for. In the UK, the Bank of England's Prudential Regulation
Authority (PRA) sets out how banks should manage it in a supervisory statement called **SS1/23**. In
plain words, it asks a bank to know which models it has, document them, have them checked
independently, watch them in use, and approve changes through a clear process.

Three documents answer those expectations here: a model card, a validation report and a monitoring
plan, with a runbook alongside for whoever operates the service.

## The model card: the leaflet in the box

A **model card** is like the leaflet folded inside a medicine box: what this is, what it's for, how
well it works, who shouldn't use it, and the side effects. Ours covers:

- **What it is:** the PD model, the bands, the survival curve, the reasons and the memo, each with its
  method.
- **Intended use:** early warning and triage for trade-credit and small-business lending teams.
- **Out of scope:** consumer credit; large corporates and groups; being the *sole* basis for a lending
  decision; pricing or provisioning without first recalibrating on the lender's own customers.
- **Training data, performance and limitations,** with the same numbers as Chapter 14.1.
- **Ethical considerations.** Cutting credit because of a high score can itself push a firm towards
  failure, so the intended response to a high band is a review, not an automatic withdrawal. Young and
  small firms score higher partly because they fail more often, so a lender should check outcomes by
  segment. And no personal data is used: no information about directors at all.

## The validation report: a second pair of eyes

A **validation report** is the review a separate team writes before a model goes live. It asks: is
the design sound, is the data right, does it perform as claimed, is it stable, and what could go wrong?
Ours is structured exactly like one, and it says plainly that it is a **self-review by the developer,
not an independent validation**. That honesty matters: an independent review is listed as an open item
before any real use.

Its summary opinion is worth quoting in spirit: *fit for its intended use as an early-warning and
triage tool, with conditions; not validated for automated credit decisions or for pricing.* The
conditions are four: use bands to route reviews, not to set limits automatically; exclude large
corporates and groups; recalibrate before pricing; and run the monthly backtest and act on its alerts.

The heart of the report is its list of **findings**: seventeen defects found and fixed during the
build, five of which would have corrupted the reported results had they shipped. Each one records how
it was found: the drift monitor, a label audit, the first real training run, the Docker end-to-end
test, a memo that said "total assets of about £0" (which exposed a bug affecting 11% of filings), and
a code review. Four items remain **open**, including the band coverage gap and the missing independent
validation.

> **A bump on the road:** with every test green, a careful code review near the end still found **six**
> real defects. One was the old-bundle trap from Chapter 11.3. Another, when no API key was set, let a
> caller dodge the rate limit by sending a different made-up key with every request. Another let the
> memo checker accept any fact-sheet number written as a ratio, like "12×". All six were fixed, and
> the memo evaluation was rerun under the stricter rule. The lesson: green tests tell you
> the code does what you thought of; a review finds what you didn't think of.

## The monitoring plan and the runbook

The **monitoring plan** is a table: what is watched (service up, latency, band mix, memo faithfulness,
drift, ranking, calibration, coverage, data freshness), how often, the threshold, the action and the
owner. Owners are roles here; in a bank they'd be named people. The **runbook** turns each alert into
steps: what to check first, how to roll back the serving store or the model, where the secrets live.

## Worth it, even for a portfolio project

Because this is what turns a model into something an organisation can rely on. And because writing it
forces honesty: you can't fill in "limitations" and "open findings" without looking hard for them.

*Want the details? See `docs/model-card.md`, `docs/validation-report.md`, `docs/monitoring-plan.md` and
`docs/runbook.md`.*

So far: Sentinel-SME has the paperwork a bank's model-risk team would ask for, including an honest list
of what's still open. One chapter remains: everything we did, distilled into a recipe for your own
project.

**Next →** [14.3 The recipe for your own project](03-the-recipe-for-your-own-project.md)
