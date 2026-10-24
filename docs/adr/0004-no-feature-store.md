# ADR 0004: Point-in-time joins and a DuckDB serving store instead of Feast

**Status:** accepted · **Date:** 2026-10-24

## Context
The plan named Feast (offline Parquet store, online Redis store) for features. Feast's main
benefits are point-in-time joins for training data, and a low-latency online store kept in
sync with the offline one.

## Decision
No Feast. Instead:
- **Training:** one `pit_join` family (`features/pit.py`) through which every feature reads
  time-stamped data, with leakage tests (ADR 0003). The observation design is a handful of
  landmark dates, not a continuous event stream, so a plain filter on `available_from <= t0`
  is all that is needed.
- **Serving:** `serving.duckdb`, a single file built from the lake and sorted by company
  number. The API applies **the same Polars feature functions** to one company's rows at
  request time, so training and serving cannot drift apart. Lookups take milliseconds.

## Why
- One entity (a company), a few feature groups, monthly data refreshes: Feast's registry,
  materialisation jobs and Redis would add three moving parts and a second definition of
  every feature, for a problem a filter and a sorted file solve.
- The real risk at this scale is **train/serve skew**, and reusing the training functions
  removes it more directly than a feature store's two parallel definitions would.
- It runs on an 8 GB laptop and on one small Fargate task with no extra services.

## When to revisit
Many models sharing features, streaming updates (e.g. daily Gazette notices scored within
the hour), or a team that needs a feature catalogue. Then Feast (or a managed store) earns
its place, with these Polars functions as its transformations.
