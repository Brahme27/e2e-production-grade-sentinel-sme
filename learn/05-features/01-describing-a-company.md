[Sentinel-SME guide](../README.md) › Part 5: Features

# 5.1 Describing a company like an analyst

In [the last chapter](../04-labels-and-time/03-sampling-and-weights.md) we built a fair sample of
company-dates, each with an ending. Now we describe each one in a way a model can learn from. A
**feature** is one fact about a company on a landmark date, written as a number or a category:
"accounts 94 days overdue", "sector: construction", "cash is 4% of total assets". Sentinel-SME uses
53 of them, in two families: how a company *behaves*, and what its balance sheet *says*.

## The way a company behaves

For a small company, *how* it deals with Companies House often says more than its numbers. These
behaviour signals exist for **every** company, including the many with no machine-readable
accounts.

**From the register on the landmark date:** how many days its accounts or its yearly confirmation
statement (a short "our details are still correct" filing) are overdue; its age; how many charges
(secured loans) are outstanding; its industry and postcode area; whether it has been proposed for
striking off; whether it changed its name recently.

**From comparing two register copies:** did it move its registered office, register a new charge,
or move its accounting year-end?

**From the filing history, over a fixed three-year window:** days since its last filing, whether
the last accounts were late and by how much, how many late filings in three years, and whether its
accounting periods are irregular.

**From the Gazette:** winding-up petitions in the last 12 months and ever, and how many were
dismissed. **From the Bank of England:** Bank Rate and how it moved over the year, used in one
experiment in Part 6.

Why should these work? Each has a human story behind it:

- **Late filing** costs a penalty, so a company that files late usually has a reason: an
  accountant who hasn't been paid, or directors who have stopped looking.
- **A longer accounting period** (year-end pushed back) delays bad news by up to six months.
- **A new charge** means a lender wanted security: sometimes for growth, often under pressure.
- **A winding-up petition** is a creditor going to court. Many are paid off; many end in
  liquidation within months.

A good doctor learns as much from *how* a patient answers ("I'll book that check-up next month…")
as from the blood test. Brightwell's behaviour tells a story too: its last two sets of accounts
were late, it pushed its year-end back, and a lender registered a new charge last spring.

One detail mattered more than expected. We only know the *month* a filing arrived, so "late" is
judged by month: filed in a month *after* the one containing the deadline (nine months after the
year-end). An early version counted days instead, and wrongly flagged companies with a 31 March
year-end that filed on time in December.

## The story in the balance sheet

For each sampled company we take its newest accounts known on the landmark date (if a year was
filed twice, the corrected one), read them as in Chapter 3.3, and compute **ratios** in the
tradition of the classic UK and US failure scores (Taffler, 1983, and Altman's Z-score for private
firms). A ratio divides one figure by another, so a corner shop and a factory can be compared on
the same scale:

| Ratio | What it asks |
|---|---|
| Working capital ÷ total assets | Is there a short-term cushion, or do bills due exceed liquid assets? |
| Net worth ÷ total assets | How much do the owners have at stake? Negative means debts exceed assets |
| Short-term creditors ÷ total assets | How much does it lean on suppliers and the tax office? |
| Current ratio and cash ratio | Can it pay this year's bills? Below 1 is a warning |
| Year-on-year change in net worth, cash and short-term debt | Which way is it heading? |
| "Turned negative" | Did net worth go from positive to negative this year? |
| Number of figures reported | Thin accounts are informative in themselves |

For Brightwell, short-term creditors are a large share of its assets and its cash is thin, though
its net worth is still positive.

Ratios of tiny numbers can explode: divide by a £3 total and you get nonsense. So each ratio is
clipped to the range covering the middle 98% of the **training** data, and the limits are learned
from training landmarks only, so the test years can't sneak in.

## When there are no figures

About a third of companies have no machine-readable accounts: paper filings, very large documents,
or none filed yet. They keep a flag saying "no financials", and the model leans on their behaviour
instead. We never invent numbers for them. In Part 6 we'll measure exactly how much each family of
facts is worth.

*Want the details? See `walkthrough/05-features/01-register-and-filing-behaviour.md`,
`02-financial-ratios.md` and `src/sentinel/features/`.*

So far: each company-date is now a row of 53 facts, all known on the day. Next, we see how all this
was built on an ordinary laptop, after the first attempt ran out of memory.

**Next →** [5.2 Building it on a laptop](02-building-it-on-a-laptop.md)
