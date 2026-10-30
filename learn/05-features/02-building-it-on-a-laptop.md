[Sentinel-SME guide](../README.md) › Part 5: Features

# 5.2 Building it on a laptop

In [the last chapter](01-describing-a-company.md) we listed the 53 facts that describe each
company. Computing them sounds routine until you remember the size: millions of companies at each
of six landmarks, and a filing history of more than 21 million rows. All of it has to run on a
laptop with 8 GB of memory, alongside a browser and an editor.

## Polars, and why not pandas

Most Python data work uses **pandas**, the classic library for tables. It is wonderful for small
and medium data, but it loads a whole table into memory and mostly works on one processor core.
For our sizes that is a recipe for crashes.

So the pipeline uses **Polars**, a newer table library written in Rust. Two things make it fit.
It uses every core of the machine at once. And it has a **lazy** mode: instead of doing each step
the moment you ask, it first writes down the whole plan (read this, filter that, join, summarise),
then works out the cheapest way to do it, often streaming data through in pieces so the whole table
never has to sit in memory. It's like a cook who reads the whole recipe before starting, and so
chops all the onions at once instead of going back to the fridge five times. pandas still appears
where some model libraries expect it, but the heavy lifting is Polars, writing Parquet files
(Chapter 3.2).

## Layers, like a kitchen

The data moves through four layers, each a folder under `data/`:

```
raw      bytes exactly as downloaded              (the groceries as delivered)
bronze   parsed into tables, nothing worked out   (washed and sorted)
silver   cleaned, joined, point-in-time correct   (chopped and prepared)
gold     model-ready rows: one per company-date   (the plated dish)
```

Each layer is built only from the one before it, and each can be rebuilt on its own. If we change
how a feature is computed, we rebuild silver and gold without downloading anything again. This
"bronze, silver, gold" naming is common in industry data teams, so you'll meet it again.

The build itself runs in four stages: **population** (every at-risk company at every landmark, with
its ending and its cheap features), **sample** (the weighted sample from Chapter 4.3),
**financials** (fetch and parse about 160,000 accounts documents) and **gold** (join everything,
compute the ratios, and label each row train, validation or test). Each stage saves its output, so
a stopped run resumes.

> **A bump on the road:** the first full run **crashed out of memory**. Polars was trying to hold
> 4.5 million companies by 60 columns, plus a sorted 21-million-row filing history, at the same
> time, while Docker's virtual machine quietly held about 2 GB of its own. Then the document fetcher
> crashed unpacking one giant set of group accounts. The fixes were all about doing less at once:
> each landmark is now processed in **11 buckets** (by the last digit of the company number, plus a
> catch-all), so every join touches about a tenth of the data, and each bucket is saved as it
> finishes. The filing history is slimmed down once and reused. Polars is limited to 4 threads for
> pipeline runs, because fewer threads means fewer buffers in memory. Documents over 15 MB (large
> groups, outside our small-company scope) are skipped, and a memory error on one document counts
> as one failed document, not a crashed job. Docker was stopped during data builds. The lesson:
> like moving house with a small van, you don't give up; you take more trips, label every box, and
> keep a list of what has already gone.

## The payoff

The result is a pipeline that rebuilds every table from public data on an ordinary laptop, resumes
after any interruption, and never needs a cloud machine. That matters for a beginner (no bills) and
for a real team too: a pipeline that runs on modest hardware is cheap to run every month, which is
exactly what we'll do in Part 11.

You'll meet one more table tool later. **DuckDB**, a database that lives in a single file, does a
similar memory-saving trick when we build the store for live scoring in Part 10.

> **Try it:** run `uv run poe dataset` (after `uv run poe ingest` has finished). It runs the four
> stages in order: population, sample, financials, gold. Expect it to take **hours**: fetching and
> parsing the accounts documents alone takes about two. It's safe to stop and rerun; finished
> buckets and documents are skipped.

*Want the details? See `walkthrough/05-features/03-building-it-on-a-laptop.md` and
`src/sentinel/dataset.py`.*

So far: the data is fetched, labelled, sampled and turned into a gold table of 176,694 rows with 53
facts each, all built on a laptop. In Part 6 we finally train some models, starting with the
simplest one we can think of.

**Next →** [6.1 The model ladder](../06-the-models/01-the-model-ladder.md)
