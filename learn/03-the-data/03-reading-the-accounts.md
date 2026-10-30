[Sentinel-SME guide](../README.md) › Part 3: The data

# 3.3 Reading the accounts

In [the last chapter](02-snapshots-and-a-clever-index.md) we learned to fetch any one company's
accounts with a single small request. Now we have to read them. That sounds easy until you see
what a set of small-company accounts actually looks like to a computer.

## A balance sheet in two sentences

A **balance sheet** is a snapshot of what a company owns and what it owes on one date, its
year-end. What it owns (cash, money customers owe it, stock, machinery) are its **assets**; what it
owes (to suppliers, the tax office, the bank) are its **liabilities**; the difference is its **net
assets**, also called net worth. Small companies like Brightwell file little more than this, and
every set of accounts also shows last year's figures alongside, so one document gives us a trend.

## Numbers with invisible labels

Small UK companies file their accounts as web pages in a format called **iXBRL** (inline XBRL).
To a person it looks like an ordinary page. Underneath, every number is wrapped in an invisible
tag saying exactly what it is: "this 12,000 is *Creditors*, in pounds, at 31 March 2024, due
within one year". It's like a shopping receipt with a machine-readable code printed under every
line. The receipt is for people; the code is for computers.

Our parser reads those tags and turns each document into about 20 named figures (cash, creditors
due within a year, current assets, net assets and so on) for **this year and last year**.

## Harder than it looks

Real filings from 2017 to 2025 differ in almost every way possible:

- **Two dictionaries of names.** Older accounts call cash `CashBankInHand`; newer ones say
  `CashBankOnHand`. Each field gets a list of known aliases.
- **The same idea, tagged two ways.** "Creditors due within one year" may be one tag, or a
  general *Creditors* tag plus a separate note saying "within one year".
- **Display formats.** `1,234`, `1.234,56`, and a dash meaning zero.
- **Scale and sign.** A figure shown as `4.5`, with hidden notes saying "in thousands" and
  "negative", really means minus £4,500.
- **Two years per page.** The parser has to pick the right date for "last year".

We read the pages with **lxml**, a fast and forgiving Python library for web pages and XML. It
copes with slightly broken pages, and we switch off its ability to reach out to the internet while
reading, because these documents come from strangers. The alternative was a full XBRL processor
such as Arelle: very accurate, but slow and heavy. We need about 20 fields from around 160,000
documents on a laptop, so a focused parser, checked hard, was the better trade.

## Sums that must add up

How do we know the parser is right? Accounting gives us a gift: rules that must always hold,
called **accounting identities**. For example:

- net current assets = current assets minus creditors due within one year;
- total assets less current liabilities = fixed assets plus net current assets;
- equity (the owners' stake) = net assets.

It's like checking a restaurant bill: whatever the waiter wrote, the items must add up to the
total. Our tests parse **ten real filings**, from a tiny dormant company to full accounts, and check
that the extracted numbers satisfy these identities **for both years**. If an alias were wrong, or
a sign or scale ignored, the sums would break and the test would fail. One real company, for
instance, reports net current liabilities of £1,383, which only comes out right if the hidden
"negative" note is respected.

Two more kinds of test back this up. A property test with hypothesis (Part 2) checks that any whole
number written the UK way, like 1,234,567, reads back as itself. And small made-up documents cover
each awkward case: dimensions, scale, sign, blank values, plain XML files and old-style names.
Altogether the parser has 25 tests.

## When numbers are missing

Many micro-companies file only a handful of figures, and some file on paper, so there is no tagged
number to read at all. When a figure isn't there, the parser says so (an empty value) instead of
guessing zero. That absence turns out to be informative in its own right, and in Part 5 it becomes
a signal.

For Brightwell, the parser pulls out its cash, its creditors due within a year, its current
assets and its net assets, this year and last. Its cash is thin, and what it owes suppliers in the
short term is large next to what it owns. Keep that in mind.

> **Try it:** run `uv run poe test`. Among the 102 tests you'll find the parser's, including the
> ten real filings checked against the accounting identities. They run offline, from copies of the
> filings kept in `tests/fixtures/`.

*Want the details? See `walkthrough/03-parsing-accounts/01-ixbrl-parser.md` and
`src/sentinel/parse/ixbrl.py`.*

So far: we can fetch any company's accounts and read them into numbers we have reason to trust.
Next, Part 4 asks the most important question in the project: what exactly counts as failure, and
when?

**Next →** [4.1 What counts as failure](../04-labels-and-time/01-what-counts-as-failure.md)
