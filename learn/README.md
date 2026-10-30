# Learn Sentinel-SME: build an early-warning system for small businesses, one small step at a time

Priya runs credit control at a timber merchant in Bradford. A joinery firm in Leeds, Brightwell
Joinery Ltd, wants £40,000 of timber on 60 days' credit. If Brightwell becomes insolvent before
it pays, Priya's company joins the queue of creditors and usually gets back pennies in the pound.
Brightwell has no credit rating, and Priya has no budget for an expensive report. Can free public
records tell her how worried to be, how soon, and why?

This guide follows Brightwell through a system we build together, from an **empty folder** to a
service that runs in **Docker**, with the cloud setup for **AWS** written down and checked.
Priya, her timber merchant and Brightwell Joinery are invented for this guide, and any
resemblance to a real company is accidental. Every number about the system itself is real.

You don't need to have built a project like this before. If you can read basic Python and you
have heard words like "machine learning" or "model", you have everything you need. Every new
idea is explained the first time it appears, in plain words and with an everyday comparison.
There is no code to read here, only the story of what we build, why we build it, which tools we
pick and why.

## The journey at a glance

```mermaid
flowchart LR
  A[1 The idea] --> B[2 Workshop setup] --> C[3 Data] --> D[4 Labels and time]
  D --> E[5 Features] --> F[6 Models] --> G[7 When, not only if]
  G --> H[8 Trust] --> I[9 Explanations] --> J[10 Serving]
  J --> K[11 Keeping it running] --> L[12 Console] --> M[13 Shipping] --> N[14 Finish line]
```

## How to read this guide

Read the chapters **in order**: each one picks up exactly where the last one stopped. A chapter
takes about five minutes. Whenever you can run something yourself, you'll see a **Try it** box
with the one command to type and what should appear. Some steps are slow (downloading the
official insolvency notices politely takes a whole night), and the box says so when that's the
case. You can read every chapter without running anything. A **bump on the road** box tells you
about a real problem we hit while building, and what it taught us. If a word ever feels
unfamiliar, the [glossary](glossary.md) explains it and points to where it first appears.

When you want the full engineering detail (exact files, numbers, settings), the
[walkthrough](../walkthrough/README.md) is the deep build log of the same project.

## Contents

### Part 1: The idea

- [1.1 A supplier's worry](01-the-idea/01-a-suppliers-worry.md): trade credit, insolvency, and why free public records can help
- [1.2 Following one company](01-the-idea/02-following-one-company.md): the finished system, told as Brightwell's journey
- [1.3 The toolbox](01-the-idea/03-the-toolbox.md): every tool we'll use, grouped by the job it does

### Part 2: Setting up the workshop

- [2.1 A home for the project](02-setting-up-the-workshop/01-a-home-for-the-project.md): a folder, Git, and a tidy layout
- [2.2 Python, uv and the lock file](02-setting-up-the-workshop/02-python-uv-and-the-lock-file.md): the same installation on every machine
- [2.3 Settings, secrets and logs](02-setting-up-the-workshop/03-settings-secrets-and-logs.md): change behaviour without changing code
- [2.4 Safety nets](02-setting-up-the-workshop/04-safety-nets.md): linters, type checks, tests, hooks and CI

### Part 3: The data

- [3.1 Free data, fetched politely](03-the-data/01-free-data-fetched-politely.md): public sources, house rules, and downloads that survive a crash
- [3.2 Snapshots and a clever index](03-the-data/02-snapshots-and-a-clever-index.md): the company register over time, and a 4 GB file read from its last page
- [3.3 Reading the accounts](03-the-data/03-reading-the-accounts.md): turning web pages into numbers that add up

### Part 4: Labels and time

- [4.1 What counts as failure](04-labels-and-time/01-what-counts-as-failure.md): the Gazette, and insolvency versus a tidy closure
- [4.2 Landmarks, and no peeking](04-labels-and-time/02-landmarks-and-no-peeking.md): seeing each company only as it looked on the day
- [4.3 Sampling and weights](04-labels-and-time/03-sampling-and-weights.md): a small sample that still speaks for five million companies

### Part 5: Features

- [5.1 Describing a company like an analyst](05-features/01-describing-a-company.md): filing habits, register changes and balance-sheet ratios
- [5.2 Building it on a laptop](05-features/02-building-it-on-a-laptop.md): Polars, data layers, and fitting millions of rows into 8 GB

### Part 6: The models

- [6.1 The model ladder](06-the-models/01-the-model-ladder.md): from a junior analyst's rule to a tuned LightGBM
- [6.2 Judging fairly on unseen years](06-the-models/02-judging-fairly.md): out-of-time tests, AUC and the riskiest 10%
- [6.3 What each kind of evidence is worth](06-the-models/03-what-the-evidence-is-worth.md): ablations, or taking ingredients out one at a time

### Part 7: When, not only if

- [7.1 Two ways to leave](07-when-not-only-if/01-two-ways-to-leave.md): survival curves and competing risks

### Part 8: Trust

- [8.1 Honest probabilities](08-trust/01-honest-probabilities.md): calibration, so "1%" really means 1 in 100
- [8.2 Risk bands with a promise](08-trust/02-risk-bands-with-a-promise.md): conformal prediction, and a promise we nearly kept

### Part 9: Explanations

- [9.1 Reasons from the model itself](09-explanations/01-reasons-from-the-model.md): TreeSHAP turned into sentences
- [9.2 A memo that can't fudge the numbers](09-explanations/02-a-memo-with-a-checker.md): an LLM writes, and code checks every figure

### Part 10: Serving

- [10.1 Scoring any company, live](10-serving/01-scoring-any-company-live.md): a DuckDB file and the same feature code as training
- [10.2 The API, watchlists and Postgres](10-serving/02-the-api-and-watchlists.md): one front door, and a book of customers to watch

### Part 11: Keeping it running

- [11.1 Jobs on a timetable](11-keeping-it-running/01-jobs-on-a-timetable.md): Prefect runs the monthly refresh and the Monday rescoring
- [11.2 Watching for drift](11-keeping-it-running/02-watching-for-drift.md): PSI, Evidently, backtests, Prometheus and Grafana
- [11.3 The lab notebook and the promotion gate](11-keeping-it-running/03-the-lab-notebook-and-the-gate.md): MLflow, and the test a new model must pass

### Part 12: The console

- [12.1 The credit analyst's console](12-the-console/01-the-credit-analysts-console.md): what Priya actually opens, and how it keeps the key safe

### Part 13: Shipping it

- [13.1 The whole stack in containers](13-shipping-it/01-the-whole-stack-in-containers.md): Docker images and compose on one laptop
- [13.2 The cloud with Terraform, and CI](13-shipping-it/02-the-cloud-with-terraform.md): AWS written as code, checked but never switched on

### Part 14: The finish line

- [14.1 Results and honest limits](14-the-finish-line/01-results-and-honest-limits.md): what we achieved, and where it falls short
- [14.2 The paperwork a bank expects](14-the-finish-line/02-the-paperwork-a-bank-expects.md): a model card and a validation report, in plain words
- [14.3 The recipe for your own project](14-the-finish-line/03-the-recipe-for-your-own-project.md): everything we did, as a checklist you can reuse

**Extras:** [Glossary](glossary.md) · [Walkthrough (deep build log)](../walkthrough/README.md)

Sentinel-SME is the second of five projects in this portfolio, after CrediSure. If you have the
whole portfolio folder, `LEARNING-PATH.md` at its top level suggests the order to read them in.
