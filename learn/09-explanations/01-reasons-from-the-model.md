[Sentinel-SME guide](../README.md) › Part 9: Explanations

# 9.1 Reasons from the model itself

In [the last chapter](../08-trust/02-risk-bands-with-a-promise.md) Brightwell landed in the *watch*
band with an honest PD. Priya's next question is the one every credit committee asks: **why?** A
score without reasons is hard to act on and harder to defend.

## A good reason, in sentences

For each company we produce a short list of **reason codes**: the facts that pushed its risk up
(**drivers**) and the facts that pulled it down (**mitigants**), each written as a sentence with the
company's real figures in it. For one company the walkthrough shows, it reads like this:

- **Raising the risk:** last accounts filed 94 days after the deadline; a winding-up petition in
  the last 12 months; liabilities exceed assets (negative net worth).
- **Lowering it:** the company is 18.2 years old; cash is 22% of total assets.

Think of a teacher's mark scheme. Not only "62%", but "+10 for method, −5 for units, −3 for a
missing diagram". The total is the same; now you know what to work on.

## Sharing out the credit: SHAP

How do we know how much each fact contributed? The answer comes from game theory. Imagine a
cricket team wins a match, and you want to share the credit fairly among the players. One fair way
is to ask, for each player, how much the team's score changes, on average, when that player is
added to every possible combination of the others. That idea is called a **Shapley value**, and
**SHAP** applies it to models: the "team" is the set of facts, and the "score" is the model's
prediction for one company. Each fact gets its fair share of the push up or down.

Calculating that the general way is slow, but for tree models there is an exact shortcut called
**TreeSHAP**, and LightGBM has it built in. So for our champion, explaining a company costs almost
nothing extra, and we don't even need a separate SHAP library.

The other rungs of the ladder explain themselves in their own ways. The glass-box EBM is a sum of
curves by design, so each curve's value *is* its contribution. For logistic regression, each fact's
contribution is its weight times its value.

## From numbers to sentences

A list like "feature 17: +0.83" means nothing to a credit committee. So each fact has a sentence
template, filled with the company's **raw** values, not the clipped ones the model saw, so the
numbers read naturally: "Last accounts filed 94 days after the deadline", "Cash is 22% of total
assets". If a fact has no sentence, or its value is missing, it never produces a reason. We would
rather show four clear reasons than five with a confusing one.

For Brightwell, the reasons Priya might see are the ones we've been noticing all along: accounts
filed late, short-term creditors a large share of total assets, thin cash. On the lowering side,
perhaps its age, or a net worth that is still positive.

## Reasons that can't disagree with the score

There is a popular shortcut: train the model, then use a *separate* explainer to guess why it said
what it said. The trouble is that the explainer can disagree with the model. Our reasons come from
the champion's own arithmetic, so they **cannot contradict the score**. When the PD goes up, the
reasons show which facts did it.

This matters beyond tidiness. UK banks follow the Prudential Regulation Authority's model-risk
principles, known as **SS1/23**, which expect a firm to understand and explain how its models reach
their outputs. We'll look at SS1/23 properly in Part 14.

## Reasons are not causes

One caution belongs in every explanation chapter. Reasons describe **the model**, not the world.
"Late filing raises the risk" means that, in the data, late filers fail more often. It does not
prove that filing on time would save a company. The lateness is usually a symptom (an unpaid
accountant, distracted directors), not the cause. The model card says exactly this, so nobody reads
a reason as advice.

> **Try it:** once the API is running (Part 10, `uv run poe api`), open `http://localhost:8000/docs`.
> The `explain` endpoint returns a company's drivers and mitigants on their own, and the `score`
> endpoint includes them alongside the PD, band and curve.

*Want the details? See `walkthrough/09-explanations-and-memo/01-reason-codes.md` and
`src/sentinel/explain/reasons.py`.*

So far: Priya can see why Brightwell scores the way it does, in sentences drawn from the model
itself. Next, an AI writes those reasons up as a credit memo, and code checks every number it uses.

**Next →** [9.2 A memo that can't fudge the numbers](02-a-memo-with-a-checker.md)
