[Sentinel-SME guide](../README.md) › Part 6: The models

# 6.3 What each kind of evidence is worth

In [the last chapter](02-judging-fairly.md) LightGBM won the contest, and we noticed that better
facts helped more than a cleverer method. Now we test that idea properly. Which kinds of evidence
does the champion really lean on?

## Taking ingredients out of the recipe

An **ablation** is an experiment where you remove one part of a system and measure what changes.
The name comes from medicine, but the idea is a kitchen one: take ingredients out of a recipe one at
a time, and see which ones you'd actually miss.

We retrain the champion LightGBM seven times, each time with a different set of feature groups.
Everything else stays fixed: the same tuned settings, the same landmarks, the same test years. Only
the columns change. That isolates the value of the *evidence* from the value of *tuning*: if a run
scores lower, it's because those facts were missing, not because the model was set up differently.

## Seven versions of the same model

| Run | What it sees | Test AUC | Riskiest-10% capture |
|---|---|---|---|
| financial_only | Balance-sheet ratios only (the classic approach) | 0.780 | 47.6% |
| filing_only | Filing behaviour only (late, overdue, year-end changes) | 0.713 | 31.7% |
| register_only | Age, type, sector, charges, strike-off notices | 0.778 | 37.2% |
| register+filing | Everything Companies House says, but no accounts figures | 0.792 | 38.7% |
| all_but_gazette | Everything except winding-up petitions | 0.840 | 51.4% |
| all | The full champion | 0.843 | 52.6% |
| all+macro | Plus Bank Rate and its change over the year | 0.845 | 52.7% |

## Four questions a lender would ask

These are the questions a lender would ask before paying for data, and now they have answers.

**Do I need the balance sheet at all?** It carries a lot of the ranking power: balance-sheet ratios
alone reach 0.780. But without any accounts figures, the register and filing behaviour together
still reach 0.792, well above the classic ratio model's 0.698 from the last chapter. That matters,
because about a third of companies have no machine-readable balance sheet. For them, behaviour is
all there is, and it's worth a great deal.

**Behaviour and accounts work best together.** Neither alone reaches 0.8; together they reach 0.843.
Late filing tells you something is wrong; the balance sheet tells you how much room there is to
absorb it. For Brightwell, it's the combination that matters: late filings *and* thin cash.

**How much do winding-up petitions add?** Surprisingly little on average: removing them costs only
0.003 of AUC. A petition is a very strong signal, but it is rare and it comes late. By the time a
creditor goes to court, the problem is usually obvious. The early-warning value comes from the
quieter signals that appear months before.

**Does the economy matter once firm-level facts are in?** Adding Bank Rate barely moved anything
(0.843 to 0.845). Within the years we have, the company's own
behaviour already reflects the pressure it is under. That could change in a sharp new shock, which
is one reason we keep watching the model after launch (Part 11).

## A finding worth telling

Put together with the ladder, the ablations tell a clear and slightly humbling story. The biggest
improvements in this project came from **finding the right evidence** (filing behaviour, register
changes, careful labels), not from model sophistication. A logistic regression with the right facts
beats the textbook ratios by a wide margin, and the glass-box EBM sits right behind LightGBM. If you
remember one lesson from Part 6, make it this one: spend your effort on the data first.

> **Try it:** `uv run poe train` runs the ablations automatically after the ladder. When it
> finishes, run `uv run poe results` to rewrite `docs/RESULTS.md`. Its section "What each kind of
> evidence is worth" holds the same table as above, written by code rather than by hand.

*Want the details? See `walkthrough/06-models/03-ablations.md` and the validation report's
sensitivity section in `docs/validation-report.md`.*

So far: we know which model wins, how it was judged, and which facts it depends on. But a yes/no
for the next 12 months is only half of Priya's question. Next, we ask *when*.

**Next →** [7.1 Two ways to leave](../07-when-not-only-if/01-two-ways-to-leave.md)
