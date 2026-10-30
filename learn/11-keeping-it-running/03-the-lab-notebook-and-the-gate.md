[Sentinel-SME guide](../README.md) › Part 11: Keeping it running

# 11.3 The lab notebook and the promotion gate

In [the last chapter](02-watching-for-drift.md) we set up the alarms. Suppose one goes off: band
coverage has slipped, and a person decides to retrain. Two questions follow. How do we keep track of
every model we've ever trained? And how do we stop a worse model from quietly replacing a better
one?

## A lab notebook for models

A good scientist writes every experiment in a lab notebook: what was tried, the settings, the
results, the date. **MLflow** is that notebook for machine learning. Every time `uv run poe train`
runs, it records each model on the ladder with its settings and its validation and test scores. The
winning model's **bundle** is attached too: one file holding everything live scoring needs (the data
preparation steps, the model, the calibration curve, the band lines and the survival curves).

Our MLflow keeps its records in a small database file, and it has a web page for browsing and
comparing runs. Hosted services such as Weights & Biases do a similar job; MLflow is free, open
source and runs comfortably on a laptop. Alongside it, the full comparison is written to
`reports/model_comparison.json`, which **is** committed to Git. Every number in the README and in
`docs/RESULTS.md` is copied from that file by code.

Because every promoted bundle is kept with its scores, MLflow also works as our record of model
versions: the place you go to see what was serving last month, and to get it back.

## The promotion gate

When retraining produces a new champion, it doesn't get the job automatically. It is a
**challenger**, and it must pass the **promotion gate**:

1. its calibration error (ECE) on the test years must be **0.01 or less**; and
2. its test AUC must be **no more than 0.005 below** the current champion's.

If it passes, its bundle replaces the one the API serves. If not, the bundle is not written, the
report records why, and the old model keeps serving. Either way, the run is in MLflow, so a rejected
challenger can still be studied. The very first training run always writes a bundle, since there is
nothing to compare against.

The small tolerance in rule 2 is deliberate. Two honest trainings can differ by a hair from noise
alone, and we don't want to block a better-calibrated model over that. A real drop is another
matter. Think of a new goalkeeper: they have to match the current one in training before they get
the shirt.

Under the PRA's model-risk principles (SS1/23, Part 14), changes to a model need a documented,
repeatable approval rule. This is ours, written as code, with the decision written down every time.

## Discipline that keeps the numbers honest

The gate only means something if the numbers feeding it are clean. Three rules from earlier chapters
make sure they are:

- the champion is chosen on the **validation** year, never on test;
- calibration and the band lines are fitted on validation and **judged** on test;
- ablations reuse the champion's settings and only switch feature groups.

## Rolling back

If a promoted model misbehaves anyway, the runbook explains the way back: open MLflow, find the
previous champion's run, download its bundle over the current one, restore the matching
`reports/model_comparison.json` from Git (the gate compares against that file), restart the API,
and check that `/ready` names the expected champion.

> **A bump on the road:** a code review near the end found a trap nobody had hit yet. If the feature
> code changed but the gate kept an *old* bundle (because the new model scored slightly worse), the
> API would load a model expecting different inputs, and every score would fail. The fix: each
> bundle now carries a version number for its feature layout. Training replaces an incompatible
> bundle, and the API refuses one outright, reporting not ready instead of serving nonsense. The
> lesson: a safety rule can create a new failure mode, so ask what happens when it says "no".

> **Try it:** `docker compose --profile mlflow up -d` starts the MLflow web page. Open
> `http://localhost:5000` and look for the experiment `sentinel-pd-12m`: one run per model, with its
> scores side by side.

*Want the details? See `walkthrough/11-mlops/03-registry-and-promotion.md`,
`walkthrough/08-trust/03-promotion-gate.md` and the "Rolling back a model" section of
`docs/runbook.md`.*

So far: every training run is recorded, a new model must earn its place, and we know how to undo a
bad release. Next, we look at what Priya actually sees: the web console.

**Next →** [12.1 The credit analyst's console](../12-the-console/01-the-credit-analysts-console.md)
