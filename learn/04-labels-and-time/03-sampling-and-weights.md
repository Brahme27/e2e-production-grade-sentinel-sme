[Sentinel-SME guide](../README.md) › Part 4: Labels and time

# 4.3 Sampling and weights

In [the last chapter](02-landmarks-and-no-peeking.md) we chose six landmark dates and promised to
use only what was known on each. Now a practical problem. At every landmark there are between 4.5
and 5.2 million active companies. Most of what we want to know about them is cheap: register
fields, filing history and Gazette notices are already on our disk. But balance-sheet figures need
one accounts document per company, fetched politely at about 1.4 seconds each. For every company
at every landmark, that would be years of downloading.

## A plain random sample fails

The obvious answer is to pick a random sample. But only about 0.5% of companies become insolvent in
a year, about 1 in 200. A random sample of 25,000 companies would hold only about 125 failures per
landmark: far too few for a model to learn what failure looks like. It's like trying to learn to
spot counterfeit notes from a bundle that contains one fake.

## Keep the interesting ones, and remember how you chose

The answer is a **stratified sample**: split the population into groups and sample each group at a
different rate. We do it in three steps.

1. **Screen** every company with a cheap signal: does the register or the Gazette show *any*
   liquidation or administration within two years of the landmark, solvent or not?
2. **Keep** 25% of the screened companies (1 in 4) and 0.25% of everyone else (1 in 400).
3. **Weigh** every row by how many real companies it stands for: 1 divided by its chance of being
   picked. A screened company carries a weight of 4; an ordinary one carries 400.

That last step is what keeps us honest. Every measurement from here on (base rates, calibration,
every score in Part 6) uses these **sampling weights**, so the sample behaves like the whole
population. Behind each ordinary row stand 400 real companies. An election poll works the same
way: pollsters deliberately interview more people in small towns, then weight each answer so the
result matches the whole country.

There is a satisfying check. Add up the weights at a landmark and you get back the number of
companies actually on the register at that date. In the first build, for example, the weights for
May 2020 summed to 4.13 million, against 4.11 million companies really on the register.

## Screening on signals, not on the final answer

Notice that step 1 uses a *signal* ("any liquidation or administration, solvent or not"), not the
final label from Chapter 4.1. That choice is deliberate. Labels keep improving: the Gazette harvest
takes a night, and labelling rules get refined. Because the sample is drawn from the
signals, plus one fixed random number per company and landmark, refining the labels never changes
who was picked or what their weights are. A rerun only *adds* newly screened companies. The
sample is stable while the answer key improves underneath it.

This sample also helps the models. Training on a sample rich in failures gives the model plenty of
examples to learn from, a bit like giving rare cases extra weight in class. Unlike some popular
tricks that invent synthetic "fake" failures, it never makes up a company that doesn't exist. The
cost is that the models' raw scores come out too high, because they saw failure far more often than
the real world does. Part 8 fixes that.

## The sample in numbers

| | |
|---|---|
| Landmarks | 6 (October 2021 to March 2025) |
| Rows in the sample | 176,694 company-dates |
| Accounts documents fetched and parsed | about 160,000 |
| Failures available to learn from | thousands at every landmark |

Brightwell might or might not be picked at a given landmark. If its register showed no liquidation
signal, it would be one of the "ordinary" companies, chosen with a 1 in 400 chance, and if chosen
it would speak for 400 companies like it. When Priya looks it up live (Part 10), none of this
matters: live scoring works for every company, sampled or not.

*Want the details? See `walkthrough/04-labels-and-time/03-sampling-and-weights.md`,
`configs/sample.yaml` and `docs/adr/0002-events-competing-risks-and-landmarks.md`.*

So far: we have endings, landmarks, a sample of 176,694 company-dates, and weights that let that
sample speak for about 5 million companies. Next, in Part 5, we turn each company-date into the
facts a model can learn from.

**Next →** [5.1 Describing a company like an analyst](../05-features/01-describing-a-company.md)
