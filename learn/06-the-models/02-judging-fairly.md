[Sentinel-SME guide](../README.md) › Part 6: The models

# 6.2 Judging fairly on unseen years

In [the last chapter](01-the-model-ladder.md) we trained a ladder of five models. Now we mark the
exam. The marking rules were fixed before anyone looked at the answers, because once you've seen
the results it is very easy to choose the rules that flatter you.

## Testing on the future

Companies fail in waves. COVID support propped many firms up in 2020 and 2021; then rising interest
rates and energy costs tipped many over in 2022 and 2023. If we shuffled all the years together and
tested on a random slice, the model would be tested on the same economic weather it trained on, and
it would look better than it really is.

So we test **out of time**. The models learn from the 2021 and 2022 landmarks, we choose between them
on 2023, and the final mark comes from 2024 and 2025, years none of them has seen. It's the
difference between practising on past exam papers and sitting this year's paper. Marking yourself on
questions you've already seen proves nothing.

## Two numbers a credit team reads

Every score is computed with the sampling weights from Chapter 4.3, so it describes the real
population of about 5 million companies, not our failure-rich sample.

**AUC** answers a ranking question. Pick one company that failed and one that didn't, at random.
How often does the model rank the failing one as riskier? A coin toss gets 0.5; a perfect model gets
1.0. Imagine a teacher predicting which students will struggle in the exam: AUC is the chance that,
for any struggling student and any comfortable one, the teacher ranked them the right way round.

**Capture in the riskiest 10%** is the number a portfolio manager cares about. Rank every company by
risk, take the top tenth, and ask what share of next year's actual failures are in that pile. If
Priya only has time to review one customer in ten, this tells her how many of the bad ones she'll
catch.

We record a few more (PR-AUC, KS, and calibration error, which Part 8 explains), and all of them are
in `docs/RESULTS.md`.

## The champion is chosen before the final mark

The rule is simple to state and hard to keep: **the best validation AUC wins**. Test scores are
reported for every model, but they can't change the choice. The winner is called the **champion**.

Every training run is also written into a lab notebook called **MLflow**, which we'll open properly
in Part 11.

## The results

Here is the ladder on the test years, 2024 and 2025:

| Model | Test AUC | Failures caught in riskiest 10% |
|---|---|---|
| B0 rules (negative net worth or overdue) | 0.645 | 26.5% |
| B1 classic ratios | 0.698 | 31.6% |
| M1 logistic regression, all facts | 0.800 | 44.7% |
| M2 EBM (glass box) | 0.834 | 52.3% |
| **M3 LightGBM (champion)** | **0.843** | **52.6%** |

LightGBM was also best on the validation year, so it became the champion fairly. In plain words:
pick a failing company and a surviving one, and it ranks the failure as riskier about 84% of the
time. And the riskiest tenth of companies hold more than half of next year's insolvencies, twice
what the junior analyst's rule finds.

Two lessons hide in that table. First, the biggest jump is from B1 to M1: the *same* simple method,
given better facts (filing behaviour, register signals), gains 0.10 of AUC. What the model knows
matters more than how clever it is. Second, the glass-box EBM is within 0.009 of LightGBM. A credit
committee that wants to read every curve gives up very little.

## Looking for weak spots

An average can hide a weakness, so the test score is also broken down by accounts type, industry and
landmark. That's where we find the honest bad news. The model is strong for the two accounts types
that hold most failures (micro-entity and "total exemption" accounts, both above 0.8), but weaker
for companies filing full accounts (AUC 0.71) and much weaker for subsidiaries of larger groups
(0.59). A subsidiary usually fails when its
parent group does, and our data can't see the group. We'll come back to these limits in Part 14.

*Want the details? See `walkthrough/06-models/02-judging-fairly.md`, `src/sentinel/models/metrics.py`
and `docs/RESULTS.md`.*

So far: we split by time, chose the champion on validation, and found that LightGBM wins, mostly
because of what it knows. Next, we take the evidence apart, one kind at a time, to see what each is
really worth.

**Next →** [6.3 What each kind of evidence is worth](03-what-the-evidence-is-worth.md)
