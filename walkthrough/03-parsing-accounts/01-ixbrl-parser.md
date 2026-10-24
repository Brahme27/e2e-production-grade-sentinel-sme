# 01: Reading the numbers out of company accounts (iXBRL)

**File:** `src/sentinel/parse/ixbrl.py` · **Tests:** `tests/unit/test_parse.py` (25 tests, 10 real filings)

## What it is
Small UK companies file their accounts as web pages. Inside each page, every number is
wrapped in an invisible tag saying what it is, for example:

```html
<ix:nonFraction name="core:Creditors" contextRef="c1y" unitRef="GBP" format="ixt:numcommadot">12,000</ix:nonFraction>
```

This says "12,000 is *Creditors*, in pounds, for the context `c1y`". Elsewhere in the page,
`c1y` is defined as "balance at 31 March 2024, **due within one year**". The format is called
**inline XBRL (iXBRL)**. The parser turns each document into about 20 named figures, such as
cash, creditors due within a year and net assets, for **this year and last year**. Every set
of accounts shows the previous year's numbers alongside, so one document gives us a trend.

**Analogy:** a shopping receipt where every line is also printed in a machine-readable code
underneath. The receipt is for people; the code is for computers. We read the code, but we
still need to know that "Cash", "Cash at bank and in hand" and "Cash bank on hand" are the
same thing.

## Why it's harder than it looks
Real filings from 2017–2025 differ in almost every way possible:

| Problem | Example | How the parser copes |
|---|---|---|
| Two versions of the tagging standard | `ix` 2008 and 2013 namespaces | Match tags by their *local* name and ignore the namespace |
| Two accounting taxonomies | Old UK GAAP `CashBankInHand`; FRS 102 `CashBankOnHand` | Aliases per field |
| Random prefixes | `core:Equity`, `ns5:Equity`, `uk-gaap-pt:…` | Drop the prefix |
| The same idea, tagged two ways | `CreditorsDueWithinOneYear`, or `Creditors` + a "within one year" dimension | Rules that check dimensions |
| Display formats | `1,234`, `1.234,56`, `-` meaning zero | One number parser, property-tested |
| Scale and sign | `4.5` with `scale="3"` and `sign="-"` is −£4,500 | Both applied |
| Two years per page | Current and comparative balance sheet | Pick the date ~1 year before the balance-sheet date |

## How we know it's right
1. **Accounting identities on real filings.** Every balance sheet obeys arithmetic:
   *net current assets = current assets − creditors due within one year*;
   *total assets less current liabilities = fixed assets + net current assets*;
   *equity = net assets*. The test parses 10 real filings, chosen from tiny dormant companies
   to full accounts, and checks that the extracted numbers satisfy these, for **both years**.
   If an alias or a dimension rule were wrong, the sums would break.
2. **Known values**, for example a company with **net current liabilities of £1,383**, which
   only parses correctly if `sign="-"` is applied.
3. **A property test** (hypothesis): any whole number formatted the UK way (`1,234,567`)
   must parse back to itself.
4. **Synthetic documents** for each edge case: dimensions, scale, sign, nil values, unknown
   contexts, plain XBRL (XML) and old-taxonomy aliases.

## Tech used and why
- **lxml** with `recover=True`: fast, and tolerant of slightly broken HTML. External entities
  and network access are switched off, because these are documents from the internet.
- **No full XBRL processor** (such as Arelle): it is accurate but slow and heavy. We need ~20
  fields from hundreds of thousands of documents on a laptop, so a focused parser checked by
  identities is the better trade-off.

## How to run
```bash
uv run pytest tests/unit/test_parse.py
uv run python scripts/fetch_fixtures.py   # refresh the fixture filings (public records)
```

## What you should see
`25 passed`. In the pipeline, each filing becomes one row with columns like `cash`,
`cash_prior`, `creditors_within_1y`, `net_assets`, and `None` wherever a small company
didn't report a figure. Micro-entities often file only a handful of numbers, and that
absence becomes a signal in its own right later.
