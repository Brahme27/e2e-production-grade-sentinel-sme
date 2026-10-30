[Sentinel-SME guide](../README.md) › Part 8: Trust

# 8.2 Risk bands with a promise

In [the last chapter](01-honest-probabilities.md) we made the PD honest. But a credit team rarely
acts on a raw percentage. It wants a small number of clear groups ("low", "watch", "high",
"critical") so that work can be routed: this pile gets a quick look, that one gets a phone call
today. And it wants to know how far it can trust those groups.

## Bands that make promises

Plenty of systems draw bands by habit: "above 2% is high". Ours make a **stated promise** that can be
checked on new data:

| Band | The promise |
|---|---|
| **watch** or worse | At least 90% of the companies that go on to fail are flagged *watch*, *high* or *critical* |
| **high** or worse | At most about 10% of healthy companies are flagged this strongly |
| **critical** | At most about 2.5% of healthy companies are flagged *critical* |
| **low** | Everything below *watch* (where at most about 10% of future failures end up) |

Think of airport security tuned so that it catches at least 9 in 10 prohibited items, while
stopping no more than 1 in 10 innocent passengers for a second look. Both halves of that promise
matter, and both can be measured.

## Conformal prediction, in plain words

The technique behind these promises is **conformal prediction**. Its core idea is surprisingly
simple to state. Take a set of past cases the model wasn't trained on (our validation year). Look
at the scores the model gave them, and the outcomes they actually had. Then draw your line at the
point where, among those past cases, the promise held. If the future behaves like that past
period, the promise holds for the future too, with a mathematical guarantee rather than a hope.

There is one twist for rare events. The textbook version promises things like "the true answer is
in this set 90% of the time". With only about 0.5% of companies failing, the honest 90% answer is
nearly always "it won't fail": correct, and useless. A credit team asks a different question: **of
the companies that will fail, how many will we have flagged?** So we draw the lines separately for
companies that failed and companies that didn't. This is called **label-conditional** (or
"Mondrian") conformal prediction:

- the *watch* line is set where 90% of the validation year's failures sit above it;
- the *high* and *critical* lines are set where only 10% and 2.5% of the survivors sit above them.

Two more details keep it fair. The lines use the **sampling weights**, so they describe the real
population. And each **industry** with at least 30 failures in the validation year gets its own
lines, because construction, hospitality and retail fail at very different rates; a single line
would over-flag some sectors and miss others. Smaller sectors share a pooled line.

The plan named a library called MAPIE for this. It didn't take sampling weights and it aims at the
textbook promise, so adapting it would have hidden the two choices that matter inside a wrapper.
Instead the method is about 80 lines of our own code, small and unit-tested.

## Did we keep the promise?

On the test years, here is how the promises held up:

- failures flagged *watch* or worse: **88.7%**, against the 90% target;
- healthy companies flagged *high* or *critical*: 10.3%, against a design of about 10%.

So the main promise fell slightly short. That's honest, and it has a known cause: the guarantee
assumes the future looks like the calibration year, and the economy moved between 2023 and 2024 and
2025. Most sectors stayed within four points of target, but some did worse: agriculture, with only
61 failures to learn from, reached **72.1%**.

Because the promise can drift, it isn't assumed; it's **watched**. The monthly check in Part 11
recomputes coverage as outcomes come in and raises an alert if it falls below 85%. The first step
on the "what next" list is to redraw the lines on the most recent finished year.

For Brightwell, *watch* means "it sits where most future failures sit". It does **not** mean
Brightwell will probably fail. Most *watch* companies survive; the band's job is to make sure the
ones that won't survive are rarely missed.

*Want the details? See `walkthrough/08-trust/02-conformal-risk-bands.md`,
`docs/adr/0005-weighted-label-conditional-conformal.md` and `src/sentinel/models/conformal.py`.*

So far: every company gets an honest PD and a band whose promise we can check, and we know where the
promise is weakest. Next, Priya wants to know *why* Brightwell is in *watch*.

**Next →** [9.1 Reasons from the model itself](../09-explanations/01-reasons-from-the-model.md)
