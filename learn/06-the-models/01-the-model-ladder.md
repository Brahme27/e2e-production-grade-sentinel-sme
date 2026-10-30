[Sentinel-SME guide](../README.md) › Part 6: The models

# 6.1 The model ladder

In [the last chapter](../05-features/02-building-it-on-a-laptop.md) we built a gold table: 176,694
company-dates, 53 facts each, and an ending for every one. Now, at last, models. Each one answers
the same question for every company and landmark: *will it become insolvent in the next 12
months?*

## Starting at the bottom

It's tempting to go straight for the most powerful model available. We don't. A fancy model is only
worth its complexity if it beats the simple ones by a margin that matters, and you can't see that
margin unless the simple ones are there too. Before buying a satnav, check it actually beats the
paper map and the friend who knows the roads. So we build a **ladder** of five models, each a step
up from the last, and judge them all the same way.

## The five rungs

**B0, the rules.** "Flag the company if its net worth is negative or its accounts are overdue."
That's what a junior analyst might do on day one. No learning at all.

**B1, the classic ratios.** A **logistic regression** on five balance-sheet ratios, in the style of
the 1970s and 1980s textbook failure scores. A logistic regression gives each input a weight, adds
them up, and squeezes the total into a probability between 0 and 1. It's the workhorse of credit
scoring because you can read every weight.

**M1, logistic regression on everything.** The same simple method, but given all 53 facts. This
rung answers a sharp question: is any gain coming from a cleverer *method*, or from better
*evidence*?

**M2, the glass box.** An **Explainable Boosting Machine (EBM)**, from Microsoft's open-source
InterpretML library. It learns one curve per feature ("how does risk change as accounts get later?")
plus a handful of pairwise effects (ten here), then adds them up. You can draw every curve and read
it, which is why it's called a **glass-box** model, as opposed to a black box whose workings are
hidden. Regulators like glass boxes, and they are often within a whisker of the strongest models.

**M3, LightGBM.** A **gradient-boosted** model: hundreds of small decision trees, each one built to
correct the mistakes of the trees before it. Picture a quiz team where every new member studies only
the questions the team keeps getting wrong. We use **LightGBM** because it is fast on an ordinary
CPU and handles missing values and categories on its own, without extra preparation. Its close
cousins, XGBoost and CatBoost, are fine alternatives; LightGBM's speed and built-in handling of gaps
suit a laptop project best.

## Tuning without peeking

A model like LightGBM has settings that aren't learned from the data: how many trees, how deep,
how fast it learns. Choosing them is called **tuning**. Trying every combination by hand (a "grid
search") wastes hours on settings that were never going to work. **Optuna** searches smarter: it
learns from each try which areas look promising and samples more there. It tries 30 settings and
keeps the one with the best score on the **validation** landmark. The test landmarks are never
touched during tuning, and the search is seeded so it gives the same answer every time.

## Getting the data ready for each model

The models need slightly different preparation. Categories such as industry and accounts type are
marked as categories. Extreme ratios are clipped, using limits learned from training landmarks
only. The linear models (B1 and M1) also need gaps filled with typical values, a "was missing" flag
for every gap, categories spread into yes/no columns, and numbers put on a common scale. EBM and
LightGBM handle missing values natively.

A missing balance sheet is itself information. Tiny companies often file on paper, and those firms
behave differently, so we never hide the gap: we let the model see it.

All models train on the sample from Chapter 4.3, rich in failures. That gives them plenty of
examples to learn from, and the over-high scores it causes are corrected later, in Part 8.

> **Try it:** run `uv run poe train` once the dataset is built. On a laptop CPU it takes about an
> hour. The log shows one line per rung, from `model name=B0_rules` up to `model name=M3_lightgbm`,
> each with its validation and test scores, and finally the chosen **champion**.

*Want the details? See `walkthrough/06-models/01-the-model-ladder.md` and
`src/sentinel/models/binary.py`.*

So far: we have five models, from a one-line rule to a tuned LightGBM, all trained the same way.
Next, we mark the exam fairly, on years none of them has seen, and find out which one wins.

**Next →** [6.2 Judging fairly on unseen years](02-judging-fairly.md)
