[Sentinel-SME guide](../README.md) › Part 14: The finish line

# 14.1 Results and honest limits

In [the last chapter](../13-shipping-it/02-the-cloud-with-terraform.md) we wrote the cloud setup down
as code. The system is built. Now we step back and ask two questions with equal care: what did we
achieve, and where does it fall short? Every number here was produced by code and can be regenerated
with one command; none was typed in by hand.

## The headline

Trained on 2021 and 2022, tested on 2024 and 2025 (years it never saw), across the whole UK register:

| | |
|---|---|
| **Ranking (AUC 0.843)** | Pick a company that failed and one that didn't: the model ranks the failure riskier 84% of the time |
| **Riskiest 10% of companies** | Hold 53% of the next year's insolvencies; the junior analyst's rule found 27% |
| **Calibration** | Predicted 0.53% would fail within a year; 0.50% did |
| **Risk bands** | Flagged 88.7% of future failures as *watch* or worse, against a 90% target |
| **When, not only if** | Predicted 1.10% insolvent by 24 months; 0.99% were. Ignoring tidy closures would have said 1.25% |
| **Credit memos** | 25 of 25 fully verified; all 340 figures traced to the evidence |
| **Speed** | 110 ms for 95% of repeat look-ups; 180 ms for a first look-up that fetches accounts live |

And the biggest lesson from the ladder: the jump came mostly from **what the model knows** (filing
behaviour, register signals), not from how clever it is. The glass-box EBM sits within 0.009 of
LightGBM.

## In pounds: a business case

Numbers like AUC are hard to take to a finance director, so the project translates them, with every
assumption stated. Picture a trade-credit book of **10,000 small-business customers** like Brightwell,
with an average exposure of **£40,000**, the test years' insolvency rate of **0.50%**, and **70%** of
the money lost when a customer fails. Each year, analysts review the riskiest 10% (1,000 customers)
and halve their credit limits.

- About **26 failures a year** would be among the customers reviewed.
- That would avoid roughly **£370,000 of losses a year**.
- The price is the workload: about **38 reviews for every failure caught**. Thirty-seven of every
  thirty-eight flagged customers would not have failed that year.

That last line is why the bands route customers to a *review*, never to an automatic limit cut. And
this is a projection from measured capture and base rates, not an observed saving.

## Where it is weak

Being clear about weaknesses is part of the result, not an embarrassment to hide:

- **Large companies and subsidiaries.** Ranking is weaker for companies filing full accounts (AUC
  0.71) and much weaker for subsidiaries (0.59). A subsidiary usually fails when its group does, and
  our data can't see the group.
- **Missing balance sheets.** 31% of companies have no machine-readable balance sheet, so their score
  rests on filing behaviour alone.
- **Bands slightly under target.** 88.7% against 90% overall, and 72.1% in agriculture, which had
  only 61 failures to learn from.
- **Top-end over-prediction.** In the riskiest tenth, the model predicts about 3.0% will fail when
  about 2.6% do. Within tolerance, but recorded.
- **No payment data.** Bureau data on late payments and court judgments isn't free, so it isn't here.

And always: it **supports a credit decision and never replaces one**.

## Next steps

1. Redraw the band lines on the latest finished year (May 2024) and recheck coverage.
2. Use the boosted survival model, which ranks better over time (0.80 against Cox's 0.75 at 12
   months), once its curves can be calibrated.
3. Add group structure (parent companies and people with significant control) to help with
   subsidiaries.
4. Seek a genuinely independent validation before any production use.

> **Try it:** run `uv run poe results`. It reads the measured reports in `reports/` and rewrites
> `docs/RESULTS.md` from scratch. If you've retrained, every table updates itself; if not, you'll get
> the same numbers you've read in this guide.

*Want the details? See `walkthrough/15-results/README.md` and `docs/RESULTS.md`.*

So far: we know what Sentinel-SME achieved, what it might be worth, and exactly where it is weak. Next,
the paperwork a bank would demand before trusting it, explained in plain words.

**Next →** [14.2 The paperwork a bank expects](02-the-paperwork-a-bank-expects.md)
