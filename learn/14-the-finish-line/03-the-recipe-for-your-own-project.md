[Sentinel-SME guide](../README.md) › Part 14: The finish line

# 14.3 The recipe for your own project

In [the last chapter](02-the-paperwork-a-bank-expects.md) we wrote the paperwork that closes the
project. You've now seen Sentinel-SME built from an empty folder to a stack that runs in Docker, with
its cloud setup checked and its limits written down. This last chapter boils all of it into a recipe
you can follow with your own idea. Tick the steps off as you go.

## 1. Start with a person and a problem

- Name one person and one decision (Priya, deciding credit for Brightwell).
- Write what "done" looks like, and what the project is **not** for.
- Check whether the evidence you need is available, free and allowed to use.

## 2. Set up the workshop before any data

- A Git repository, a `.gitignore` for secrets and data, `.gitattributes` for line endings.
- A `src/` layout organised by job, not by type.
- uv, a pinned Python version, a lock file, and dependency groups that keep production images slim.
- One checked settings class with a prefix; secrets only in `.env` or a secret store.
- Structured logs; ruff, mypy, pytest with a coverage gate; pre-commit with gitleaks; CI on every
  push; poe for short command names.

## 3. Get the data honestly

- Prefer sources anyone can rebuild from, and write the choice in an ADR.
- Download politely: robots.txt, crawl delays, retries, a cache.
- Make long jobs safe to stop: resumable downloads, atomic writes, work in buckets.
- Keep layers: raw as downloaded, then bronze, silver and gold.
- Check data against rules that must hold, like accounting identities.

## 4. Define the label, and respect time

- Write down exactly what counts as the event, and hunt for look-alikes (solvent liquidations).
- Keep different endings apart if they exist (competing risks).
- Give every row the date it became knowable, and filter on it everywhere.
- Write a leakage test that changes the future and proves the past didn't move.
- Split by time: train, validate, test.
- If the event is rare, sample with weights, and use the weights in every measurement.

## 5. Build features that tell a story

- Describe behaviour, not only balances; it often matters more.
- Never invent missing values; let "missing" be a signal.
- Fit any limits (clipping, scaling) on training data only.
- Make it fit your hardware: lazy, streaming tools, fewer threads, smaller pieces.

## 6. Climb the ladder, and judge fairly

- Start with a rule and a classic model. Add complexity only if it earns its place.
- Tune on validation, choose the champion on validation, look at test once.
- Report numbers people can use (top-10% capture) next to the textbook ones (AUC).
- Break results down by segment to find the weak spots.
- Run ablations to learn what each kind of evidence is worth.

## 7. Make it trustworthy

- Calibrate probabilities and measure the error (ECE).
- Turn scores into bands with stated, checkable promises (conformal prediction).
- Add a promotion gate so no worse model replaces a better one.

## 8. Explain it, and box in the AI

- Reasons from the model itself (SHAP), in plain sentences, with a note that they aren't causes.
- If an LLM writes text, give it only a fact sheet, and check its numbers with code. Flag, don't hide.

## 9. Serve it

- Use the same feature code in serving as in training.
- An API with keys, rate limits, `/health`, `/ready` and `/metrics`.
- Test against a database as strict as production's.

## 10. Keep it running

- Schedule the refreshes; keep retraining a human decision.
- Watch drift, realised performance and service health, each with a threshold and an action.
- Record every training run, and know how to roll back.

## 11. Ship it

- Slim container images, non-root users, data mounted rather than baked in, memory limits.
- One compose file for the whole stack, with optional profiles.
- Infrastructure as code, validated in CI, with a budget alert. Apply when you're ready to pay.

## 12. Tell the truth about it

- Generate every reported number from code (`uv run poe results`).
- Translate results into business terms, with assumptions stated.
- Write the model card, the validation report with its findings, the monitoring plan and the
  runbook.
- List the limits plainly. They are part of the result.

## A last word

You don't have to do all of this at once. Sentinel-SME was built one small, tested chunk at a time,
with a commit for each. Pick a problem you care about, set up the workshop, and take the first step.
The rest follows the same road.

*Want the details? See the whole `walkthrough/`, starting from `walkthrough/README.md`.*

So far: you have followed Sentinel-SME from a supplier's worry to a finished, documented system, and
you have the recipe to build your own. Thank you for reading. If you have the whole portfolio, the
next project in the reading order is RegLens.

**Next →** [Back to the Sentinel-SME guide](../README.md)
