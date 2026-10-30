[Sentinel-SME guide](../README.md) › Part 11: Keeping it running

# 11.1 Jobs on a timetable

In [the last chapter](../10-serving/02-the-api-and-watchlists.md) we opened the API's front door and
gave Priya a watchlist. Launch day is not the end of the story, though. Companies House publishes a
new register every month, new accounts arrive daily, the Gazette prints new notices, and Priya's
watchlist needs rescoring every week. Keeping a model useful after launch is called **MLOps**
(machine-learning operations), and it starts with a timetable.

## Who does what, and when

The pipeline is split into named jobs, each run on its own schedule:

| Job | When | What it does |
|---|---|---|
| Ingest public data | 3rd of each month | New register copy, accounts index, Gazette notices, Bank Rate (retries twice if it fails) |
| Refresh the serving store | 4th of each month | Rebuild the DuckDB file so live scores use the new data |
| Monitor | 5th of each month | Drift report and a check of how past predictions turned out (next chapter) |
| Rescore watchlists | Every Monday | Score every watchlist again; post any two-band jumps to Slack or Teams |
| Build the dataset; retrain | Only when a person decides | Rebuild the training table; train and compare models |

A restaurant kitchen runs on a prep list like this: what happens every morning, every Monday, every
month, and which jobs only the head chef starts.

So on a Monday morning, Brightwell is rescored with whatever Companies House has learned since last
week. If it has jumped from *watch* to *critical*, Priya's team sees an alert before their first
coffee.

## Prefect, the conductor

We run the timetable with **Prefect**, a Python tool for **orchestrating** work: turning ordinary
functions into named "flows" with schedules, automatic retries, a history of every run and a web
page to see what happened. Each flow is a thin wrapper around a plain function that already has its
own tests, so Prefect adds timing and bookkeeping without hiding any logic.

The simplest alternative is **cron**, the Unix alarm clock for programs. It starts jobs on time, but
offers no retries, no run history and no view of what failed. At the heavy end sits **Apache
Airflow**, which needs its own scheduler, database and web server. Prefect sits comfortably in
between: Python-first, light enough for a laptop.

On a laptop, one container runs all the schedules (Part 13). In the AWS design, a cloud alarm clock,
EventBridge Scheduler, starts the same worker image with a different command for each job, so
nothing runs, or costs money, between jobs.

## Retraining stays a human decision

Notice that retraining is not on the automatic timetable. That's deliberate. An automatically
retrained credit model can quietly learn from a broken month of data (a half-finished download, a
change in a file format) and spread the damage to every score. Here, retraining happens when a
person decides, usually because the monitoring in the next chapter crosses a threshold, or once a
year. And even then, a new model must pass a gate before it replaces the old one (Chapter 11.3).

> **A bump on the road:** the first monitoring run failed before it measured anything. Prefect 3.8
> doesn't work with FastAPI 0.151 or newer, and our API needs the newer FastAPI. Neither library was
> wrong on its own; they had drifted apart. The fix was to require Prefect 3.9 or newer, with a
> comment in `pyproject.toml` saying exactly why. The lesson: two libraries that
> share a dependency can break each other, so pin versions on purpose and write down the reason.

> **Try it:** `docker compose --profile scheduler up -d` starts the worker that runs every schedule
> (the stack from Part 13 must be built first, and the pipeline run once). Stop it with
> `docker compose down`.

*Want the details? See `walkthrough/11-mlops/01-flows-and-schedules.md`, `src/sentinel/flows.py` and
`docs/runbook.md`.*

So far: the data refreshes itself monthly and the watchlists every Monday, while retraining stays a
human decision. Next, we watch for the moment the world stops looking like the data the model
learned from.

**Next →** [11.2 Watching for drift](02-watching-for-drift.md)
