[Sentinel-SME guide](../README.md) › Part 1: The idea

# 1.2 Following one company

In [the last chapter](01-a-suppliers-worry.md) we met Priya's question and saw that the evidence
to answer it is public. Now let's jump ahead to the end. Imagine Sentinel-SME is finished, and
Priya types "Brightwell Joinery" into it. Every stop on this route is a part of this guide, so
this chapter is also your map.

## The route

```
Priya types "Brightwell Joinery"
      │
      ▼
① Look-up ───────── its register entry, filing history and any Gazette notices
      │
      ▼
② Latest accounts ─ fetched live from Companies House and read as numbers
      │
      ▼
③ Features ──────── 53 facts about Brightwell, as known today
      │
      ▼
④ PD ────────────── chance of insolvency in the next 12 months, made honest
⑤ Risk band ─────── low, watch, high or critical, each with a stated promise
⑥ Risk curve ────── chance of insolvency by 6, 12, 18 and 24 months
⑦ Reasons ───────── what pushed the risk up, and what pulled it down
      │
      ▼
⑧ Credit memo ───── drafted by an AI, every number checked by code
      │
      ▼
⑨ Watchlist ─────── rescored every Monday; a big jump raises an alert
```

Let's walk it slowly.

**① The look-up** finds Brightwell among about 5 million companies in a few milliseconds. Behind
it sit months of careful downloading: copies of the whole company register taken at different
dates, an index of every set of accounts filed since 2018, and the official insolvency notices.
That is Part 3.

**② The latest accounts** are Brightwell's most recent balance sheet. Small companies file it as
a web page with hidden tags around each number, and the system fetches that one page and reads
the numbers out of it. Also Part 3.

**③ The features** are the facts a model learns from: how late Brightwell filed its last
accounts, whether it moved its year-end, whether a lender recently registered a claim over its
assets, how its cash compares with what it owes. Every fact must be one that was knowable on the
day, never a peek at the future. Parts 4 and 5 are all about getting this right.

**④ The PD** comes from a machine-learning model, LightGBM, which beat four simpler rivals in a
fair contest on years it had never seen (Part 6). Its raw output is then corrected so that "1%"
really means about 1 in 100 (Part 8).

**⑤ The risk band** puts Brightwell in one of four groups. Each band comes with a promise that
we can check, for example "at least 9 in 10 future failures will be flagged *watch* or worse".
Let's say Brightwell lands in **watch**: not alarming, but worth a closer look. Part 8 again.

**⑥ The risk curve** answers "by when?". It also allows for the fact that a company can close
down tidily instead of failing, which turns out to matter a lot. That's Part 7.

**⑦ The reasons** come from the model itself, written as sentences a credit committee can read:
"accounts filed late", "short-term creditors are a large share of total assets". Part 9.

**⑧ The credit memo** is a one-page summary written by a large language model (**LLM**), an AI
that reads and writes text. LLMs sometimes get numbers wrong in fluent, confident sentences, so
a checker written in plain code matches every figure in the memo against the evidence before
Priya sees it. Also Part 9.

**⑨ The watchlist** is where Priya keeps her customers. Each Monday the system rescores all of
them, and if Brightwell jumps two bands (say, from *watch* to *critical*), an alert goes to her
team's chat channel. Parts 10 and 11.

## Priya still decides

Sentinel-SME doesn't say yes or no. With Brightwell in *watch*, Priya might still sell the
timber, but on a smaller limit or shorter terms, and set a date to look again. The system gives
her evidence and timing; the decision stays hers.

## Around the route

A few things keep the system honest after launch: jobs that refresh the data every month, checks
that notice when today's companies stop looking like the ones the model learned from, and a rule
that stops a weaker model from replacing a stronger one (Part 11). There is also a web console
with three pages, one per company, one for watchlists and one for the model's report card
(Part 12).

## The engineering that makes it real

Finally, there is the layer that turns clever analysis into a real system: automated **tests**
on every change (Part 2), **Docker** so the whole stack runs the same on any laptop, **Terraform**
so the AWS setup is written down as code (Part 13), and the paperwork a bank's model-risk team
expects (Part 14).

## A picture of "done"

The whole data pipeline can be rebuilt from free public sources with no keys, one command starts
the API, the database and the console on a laptop, and every number in the project's README was
produced by code, not typed by hand.

*Want the details? See `walkthrough/README.md` and the project's `README.md`.*

So far: you have seen the whole route once. Next, we open the toolbox and meet the tools we'll
use along the way.

**Next →** [1.3 The toolbox](03-the-toolbox.md)
