[Sentinel-SME guide](../README.md) › Part 4: Labels and time

# 4.2 Landmarks, and no peeking

In [the last chapter](01-what-counts-as-failure.md) we gave every company an ending and a date.
Now we have to decide *when* we look at each company, and make sure we only use what was known on
that day. This is the subtlest idea in the project, and getting it wrong is the most common way a
model looks brilliant in testing and fails in real life.

## The cheat that looks like skill

Imagine predicting the result of a cricket match after glancing at tomorrow's newspaper. You would
be right every time, and you would have learned nothing. Models can cheat in the same way, without
anyone intending it. If a single piece of information from *after* the prediction date slips into
the inputs, the model learns to read the future. This is called **look-ahead leakage**, and company
data is full of traps for it:

- **Accounts filed after the insolvency.** Liquidators sometimes file final accounts, which would
  reveal the ending.
- **Today's register used for the past.** "Accounts overdue" from the 2026 file says nothing
  reliable about May 2024.
- **The year-end is not the filing date.** Brightwell's accounts *for* the year to December 2023
  might be *filed* in September 2024. If we stand in May 2024, those numbers didn't exist yet, even
  though they describe an earlier period.

## Standing on a landmark

A **landmark** is a date on which we "stand", look at every active company using only what was
known that day, and then watch what happens over the next two years. Our landmarks are the dates
of the register copies, so the register part is right by construction. There are six, split by
time:

```
2021-10   2022-03   2022-10   │   2023-08   │   2024-05   2025-03   │ follow-up ends
   train    train     train   │  validate   │    test      test     │   2026-10-01
 (learn the patterns)         │ (choose and │ (judge on years it    │
                              │  calibrate) │  never saw)           │
```

The model learns from the first three, we use the fourth to choose between models and fine-tune
them, and the last two are the final exam, looked at once. The same company can appear at several
landmarks, as it looked on each date. Splitting by time, not at random, mirrors real use: trained
on the past, scoring the future. Part 6 explains why that matters so much.

## The one rule

Every piece of data carries the date the outside world could first have known it, which we call
`available_from`:

- a register field: the date of that register copy;
- a set of accounts: the **end of the month** it was filed (remember, we only know the month);
- a Gazette notice: its publication date.

And every feature is built through one small family of functions that keeps only rows with
`available_from` on or before the landmark. Nothing else is allowed to read a source directly. A
historian writing about 1990 may not quote a newspaper from 1995, however relevant it is; this
rule is that discipline, written as code.

How do we know it works? A **leakage test** builds a made-up company history, then rewrites and
deletes everything after the landmark, and checks that the features on the landmark don't change
by a single value. If anything from the future had leaked in, they would.

> **A bump on the road:** the first build had eight landmarks, starting in May 2020. Later, the
> drift monitor (Part 11) flagged two features that looked very different between training and
> test years. Neither was real change. The accounts index only goes back to May 2018, so in 2020 a
> company could show at most two years of filings and looked like it rarely filed or was rarely
> late. And Companies House's older files left the "micro entity" accounts type blank: 1.2 million
> blanks in 2020 became 1.36 million "MICRO ENTITY" from late 2021. It's like comparing exam marks
> with a year when half the papers were lost: the "drop" is the missing papers, not the students.
> The fix: every filing feature looks back exactly three years, everywhere, blank is read as micro
> entity, and the first landmark is October 2021, the first that can see three full years. The
> lesson: data can change shape over time even when the world doesn't.

*Want the details? See `walkthrough/04-labels-and-time/02-landmarks-and-point-in-time.md` and
`docs/adr/0003-point-in-time-correctness.md`.*

So far: we look at companies on six landmark dates, using only what was knowable then, and a test
proves it. Next, a practical problem: 5 million companies per landmark is far too many to fetch
accounts for. How do we take a sample without fooling ourselves?

**Next →** [4.3 Sampling and weights](03-sampling-and-weights.md)
