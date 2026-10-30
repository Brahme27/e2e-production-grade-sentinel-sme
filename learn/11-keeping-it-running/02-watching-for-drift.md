[Sentinel-SME guide](../README.md) › Part 11: Keeping it running

# 11.2 Watching for drift

In [the last chapter](01-jobs-on-a-timetable.md) we put the pipeline on a timetable. But a model that
runs on time can still go quietly wrong. The economy shifts, Companies House changes a file format,
a download half-fails. Nothing crashes; the scores slowly stop meaning what they used to. So we
watch, in three different ways.

## Three kinds of watching

| Kind | The question | How |
|---|---|---|
| **Data drift** | Do today's companies look like the ones the model learned from? | PSI per feature, plus an Evidently report |
| **Realised performance** | Now that outcomes are known, did the model rank and calibrate well? | A monthly backtest on each landmark that has matured |
| **Service health** | Is the API up, fast and behaving normally? | Prometheus alerts and a Grafana dashboard |

A pilot does all three: watches the instruments (service health), the weather ahead (drift), and
checks after landing whether the forecast was right (the backtest).

## Drift, and the PSI

**Data drift** means the inputs have changed: the companies being scored today look different from
the ones in training. Imagine a tailor who took everyone's measurements years ago. If customers
have changed shape, the old patterns stop fitting, however well they were cut.

The credit industry's standard drift number is the **population stability index (PSI)**. Split a
feature's training values into ten equal-sized groups. Then see what share of today's companies
falls into each group. If nothing changed, each still holds about a tenth; PSI adds up how far the
shares moved. Below 0.10 is stable, 0.10 to 0.25 is "watch", and above 0.25 means "investigate".
Missing values get their own group, because a sudden jump in *missing* values (a changed file
format, say) is exactly the kind of drift that breaks models without a sound.

Both samples are drawn using the sampling weights, so they look like the real population. Without
that, "drift" would only mean "fewer insolvent companies in this sample".

Alongside the numbers, **Evidently**, an open-source monitoring library, writes an HTML report with a
chart and a statistical test for every feature, for a person to browse. The PSI numbers raise the
alarm; the Evidently report helps you understand it.

Today, two features sit in "watch" (both about how long ago the last accounts were made up or how
long the last accounting period was, with PSI around 0.11) and the rest are stable.

## It paid for itself on day one

Remember the two landmarks we dropped in Chapter 4.2? This is the monitor that found them. Its first
full run flagged the accounts type with a PSI of 1.40 and the count of filings with 0.40, huge
numbers for real change. Neither was real: one was an old blank category in Companies House's files,
the other a filing history that didn't reach back far enough. After the fixes, both alerts
disappeared and test AUC moved by only 0.002. The monitor had caught data bugs that no unit test
would have.

## Checking the forecasts: the backtest

Insolvency takes time to happen, so every month some older landmark "matures": we can now see which
of its companies failed within 12 months. The **backtest** scores the model on each matured landmark:
how well did it rank (the Gini, which is 2 × AUC − 1), did predicted rates match what happened, and
were at least 90% of failures flagged *watch* or worse? It raises an alert if the predicted-to-actual
ratio leaves the range 0.67 to 1.5, if band coverage falls below 85%, or if the Gini drops more than
5 points below its validation level.

## Service health: Prometheus and Grafana

**Prometheus** visits the API's `/metrics` page every few seconds, stores the numbers, and checks
alert rules. **Grafana** draws them as a dashboard. Our four alert rules fire when:

- the slowest 5% of scores take more than 2 seconds (Companies House slow, or the store missing);
- more than 15% of scores land in *critical* (almost certainly a data fault, not a sudden wave of
  failures);
- more than 5% of memos are flagged by the numeric checker;
- Prometheus can't reach the API for 2 minutes.

Each alert has a matching entry in the **runbook**, a short guide for whoever is on duty: what it
means, what to check, how to roll back.

> **Try it:** `docker compose --profile monitoring up -d` adds Prometheus and Grafana to the running
> stack. Open Grafana at `http://localhost:3001` to see the dashboard.

*Want the details? See `walkthrough/11-mlops/02-monitoring.md`, `docs/monitoring-plan.md` and
`docs/runbook.md`.*

So far: drift, real-world accuracy and service health are all watched, with thresholds and a plan
for each alert. Next, what happens when the monitoring says "retrain": the lab notebook, and the
gate a new model must pass.

**Next →** [11.3 The lab notebook and the promotion gate](03-the-lab-notebook-and-the-gate.md)
