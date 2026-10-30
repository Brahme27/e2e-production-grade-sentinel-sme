[Sentinel-SME guide](../README.md) › Part 7: When, not only if

# 7.1 Two ways to leave

In [the last chapter](../06-the-models/03-what-the-evidence-is-worth.md) we learned which facts the
champion relies on. But it answers one question only: will this company fail within 12 months? A
lender with a three-year loan wants more: the chance of insolvency within 6, 12, 18 and 24 months.
That calls for a different family of models.

## Survival analysis, in one picture

**Survival analysis** models the *time until* something happens. It started in medicine (time
until a patient recovers or relapses), and it has one special skill: it copes with stories that
aren't finished yet. A company still trading when our data ends, on 1 October 2026, hasn't "not
failed"; we haven't seen its ending yet. That situation is called **censoring**. Think of testing
how long phone batteries last when some phones are still running at the end of the test: you can't
throw those phones away, and you can't pretend they died.

## The catch: a second way out

Here's what makes our case interesting. A company can leave the register in **two** ways:
insolvency, or a tidy closure (Chapter 4.1). Roughly 1 in 10 small UK companies closes in a typical
year, but only about 1 in 200 becomes insolvent. And a company that has already closed tidily
**cannot** later become insolvent.

The textbook shortcut treats closures as "still at risk, not yet failed". That quietly assumes those
closed companies are still out there and could still go bust, so it **overstates** insolvency, and
the error grows the further ahead you look. Picture a marathon where you're forecasting hamstring
injuries. Runners who stop for a coffee and go home can't pull a hamstring later. Counting them as
still running inflates your injury forecast. Modelling the two exits separately is called
**competing risks**.

## Building the curve

We fit two models side by side, using the same facts as before (age, overdue filings, lateness,
petitions, net worth, cash and so on): one for the risk of insolvency, one for the risk of a tidy
exit. Each is a **Cox model**, the classic survival model. It describes the **hazard**, the risk of
the event happening *right now* given the company has made it this far, as a baseline that changes
over time, scaled up or down by the company's facts.

The two are then combined into a **cumulative incidence curve**: day by day, add up "the chance the
company is still around" times "the chance it becomes insolvent today". Because the tidy-exit model
steadily removes companies from the "still around" pool, the curve never counts closed firms as at
risk. That's the line drawn on Priya's screen for Brightwell, rising gently over 24 months.

We use **lifelines**, a mature Python survival library, because it accepts our sampling weights and
exposes the pieces needed to build this curve by hand. A second library, **scikit-survival**,
provides a rival: a gradient-boosted survival model, the survival cousin of LightGBM.

## Checking the curves

A curve can look plausible and still be wrong, so we check it on the test years three ways. First,
against **what actually happened**, counted without any model, correctly handling closures and
unfinished stories. Second, by **ranking** at each horizon: among companies whose outcome is known,
are those that failed ranked above those that didn't? Third, against the boosted rival.

| By 24 months (test years) | Insolvency rate |
|---|---|
| What actually happened | 0.99% |
| Our competing-risks curve | 1.10% |
| The textbook shortcut, ignoring closures | 1.25% |

The competing-risks curve sits much closer to reality, and the shortcut's error is exactly the kind
we expected: too high, and growing with the horizon.

The honest twist: the Cox curves rank companies less well than the LightGBM PD (a ranking score of
about 0.75 at 12 months, against 0.843). The boosted rival ranks better (about 0.80) but doesn't
produce a trustworthy curve. So each tool does the job it's best at: the **PD ranks** companies,
and the **curve shows timing**. A better-calibrated boosted curve is on the "what next" list.

> **A bump on the road:** the first fit on real data failed outright. Some facts are day counts
> running into the thousands, and inside the model they're used as powers of *e*. A few thousand in
> an exponent is a number too large for the computer to hold, so the fit overflowed. The fix was to
> put every fact on a common scale first, cap extreme values, drop facts with no variation, and
> retry with a gentler fit if needed. The boosted rival had its own surprise: trained with the
> sampling weights it ranked *worse than a coin toss* and took 1.8 hours, so it now trains without
> weights on a smaller subsample in about six minutes. The lesson: real data finds the numerical
> edges that tidy examples never reach.

*Want the details? See `walkthrough/07-survival/01-competing-risks.md`, `02-checking-the-curves.md`
and `src/sentinel/models/survival.py`.*

So far: we can say not only *whether* a company is risky but *when* the risk builds up, without
mistaking a retirement for a failure. Next, we make sure the probabilities themselves mean what they
say.

**Next →** [8.1 Honest probabilities](../08-trust/01-honest-probabilities.md)
