[Sentinel-SME guide](../README.md) › Part 8: Trust

# 8.1 Honest probabilities

In [the last chapter](../07-when-not-only-if/01-two-ways-to-leave.md) we learned to say *when* the
risk builds up. Now we return to the 12-month PD and ask a question that sounds pedantic but
matters enormously: when the model says "1%", does it really mean 1 in 100?

## Good at ranking, bad at numbers

Out of the box, it doesn't. Remember how we built the sample in Chapter 4.3: we kept 1 in 4 of the
companies showing danger signals but only 1 in 400 of everyone else. The models learned from a world
where failure is far more common than in reality. Their raw scores *rank* companies well (the riskier
one usually gets the higher score), but the scores themselves are far too high. A raw 0.3 might
really mean about 1%.

A bathroom scale that always reads 5 kg heavy still tells you who in the family is heavier. To know
anyone's actual weight, though, you have to correct it against a known weight.

Does the actual number matter if the ranking is right? Very much. A credit team uses the PD for more
than sorting. **Expected loss**, the average amount a lender should expect to lose on a customer, is
PD × exposure × loss given default (the share of the money owed that is lost if the customer fails).
Credit limits, prices and provisions all depend on that. A PD that is three times too high would
make Priya turn away good customers; one that is too low would leave her exposed.

## Correcting the scale: calibration

**Calibration** is the step that turns a ranking score into an honest probability. We use
**isotonic regression**, which fits a stair-step curve from raw score to real-world probability. Its
one rule is that the curve may only go up, so a riskier score can never receive a lower PD. Beyond
that, it assumes no particular shape.

Three details make it trustworthy:

- It is fitted on the **validation** landmark (2023), not the training years, so it learns from
  companies the model wasn't trained on.
- It uses the **sampling weights**, so it learns real-world frequencies rather than the sample's.
- It comes from **scikit-learn**, the standard Python machine-learning toolkit.

The common alternative, Platt scaling, fits a smooth S-shaped curve instead. It works well when data
is scarce, but it forces a shape on the answer. With tens of thousands of validation rows we have
enough data to let isotonic regression find the shape for itself without overfitting.

## Measuring honesty: ECE

How do we check it worked? We use **expected calibration error (ECE)**. Sort the test companies into
ten groups by their predicted PD. In each group, compare the average prediction with the share that
actually failed. ECE is the weighted average gap between the two. A perfectly calibrated model scores
zero.

Because only about 0.5% of companies fail in a year, the numbers are small. An ECE of 0.002 would
mean predictions are off by about 0.2 percentage points on average. Ours, for the champion on the
test years, is **0.0005**: off by about 0.05 points. Put more plainly, the model predicted that
0.53% of companies would become insolvent within a year, and 0.50% did.

The console's Model page draws this as a **reliability chart**: ten bars for what happened, a line
for what was predicted, and the hope that the bars meet the line. They do, closely.

## Where it isn't perfect

Honesty applies to the check itself. In the riskiest tenth of companies, the model **over-predicts**
by about 16% in relative terms: it predicts about 3.0% will fail, and about 2.6% did. That is within
the tolerance we set, but it's recorded as an open item in the validation report (Part 14), to be
rechecked after the next recalibration. On the training years the opposite happens, slightly
under-predicting, because the calibrator was fitted on validation. Being able to say exactly where a
model is off is part of what makes it trustworthy.

For Brightwell, calibration means that whatever PD Priya sees is a real-world chance she can put
into her own sums: multiply it by the £40,000 she's considering, and by how much she'd lose if
Brightwell failed, and she has an expected loss in pounds.

*Want the details? See `walkthrough/08-trust/01-calibration.md` and
`src/sentinel/models/calibrate.py`.*

So far: the PD now means what it says, and we can measure how closely. Next, we add something a
single number can't give: a risk band that comes with a written promise.

**Next →** [8.2 Risk bands with a promise](02-risk-bands-with-a-promise.md)
