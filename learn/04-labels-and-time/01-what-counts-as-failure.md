[Sentinel-SME guide](../README.md) › Part 4: Labels and time

# 4.1 What counts as failure

In [the last chapter](../03-the-data/03-reading-the-accounts.md) we learned to read a company's
accounts. We can now describe companies. But a model learns by example, and every example needs
an answer: did this company fail, and when? That answer is called the **label**. Think of the
answer key at the back of a maths textbook: without it, practising teaches you nothing. Labels are
the most important design decision in this project, so let's get them exactly right.

## The Gazette: the official noticeboard

When a UK company enters administration or liquidation, the appointment must be published in **The
Gazette**, the country's official public record, with the date and usually the company number. That
makes it the most reliable free source of failures. Our polite downloader harvests it at the
10-second pace it asks for, about 272,000 notices in all.

We don't take every kind of notice, and we don't treat them all the same way:

| Notice | How we use it |
|---|---|
| Administrators appointed; administration orders | An insolvency event |
| Liquidators appointed in a *creditors'* voluntary liquidation | An insolvency event |
| Winding-up orders (a court closes the company) | An insolvency event |
| Petitions to wind up a company | A warning sign (a feature), never the label |
| Liquidators appointed in a *members'* voluntary liquidation | A **solvent** exit, not a failure |

A winding-up **petition** is a creditor going to court to demand payment. Many are paid or
dismissed, so a petition is a powerful clue but not a failure in itself.

## Matching notices to companies

Appointment notices begin with "Company Number: …", so nearly all of them match a company directly.
Petitions often bury the number further down, so only about two-thirds match that way. The rest are
matched by name, tidied up first ("The Acme Widgets Limited" becomes "ACME WIDGETS LTD"), but **only
if exactly one company on the register has that name**. If two companies share it, the notice stays
unmatched. A missed match costs a little information; a wrong match would put a failure on a
healthy company's record.

## Three endings

For every company we look at, the story ends in one of three ways:

1. **Insolvency**: a formal procedure because it can't pay its debts. This is what we predict.
2. **Solvent exit**: it leaves the register *without* failing. The owner retires and has it struck
   off, or the owners wind up a healthy company.
3. **Still going**: neither happened before our data ends, on 1 October 2026.

Remember the two shops from Chapter 1.1, one closing with a thank-you sign and one with the
bailiffs at the door. A credit model that counts the retirement as a failure learns nonsense. Each
company can leave in one of two ways, and whichever comes first ends its story. Statisticians call
this **competing risks**, and Part 7 builds a whole model around it.

If Brightwell's owner decided to retire and close the firm tidily, that would be a solvent exit. If
its creditors pushed it into liquidation, that would be insolvency. Only the second costs Priya
money.

## Dates

For an insolvency, the best date is the Gazette's publication date for the first appointment
notice. That covers 93% of the events. For the rest, where only the register shows a status like
"Liquidation", we take the midpoint between the last register copy without that status and the
first one with it. That is accurate to within a few months, and the limitation is written down.

> **A bump on the road:** the register's "Liquidation" status hides a trap. It covers **both**
> creditors' liquidations (insolvent) and **members'** voluntary liquidations, where a healthy
> company is wound up in an orderly way, often to hand its savings to the owners. Members'
> liquidations are about a third of all liquidations. Counting them as failures would have filled
> our answer key with healthy companies. So we also harvested the Gazette's members'-liquidation
> notices (76,490 of them), and when one explains the status, the company counts as a solvent exit.
> The lesson: before you trust a label, ask what else could produce the same signal.

Two smaller rules follow the same spirit. A receiver appointed over one charged asset, often a
property, while the company keeps trading, is **not** an insolvency. And a petition stays a
warning sign, never the label.

*Want the details? See `walkthrough/02-data-sources/04-the-gazette.md`,
`walkthrough/04-labels-and-time/01-what-counts-as-failure.md` and
`docs/adr/0002-events-competing-risks-and-landmarks.md`.*

So far: every company now has an ending (insolvent, closed tidily or still going) and a date for it.
Next comes the subtlest idea in the project: making sure that when we describe a company, we only
use what was known at the time.

**Next →** [4.2 Landmarks, and no peeking](02-landmarks-and-no-peeking.md)
