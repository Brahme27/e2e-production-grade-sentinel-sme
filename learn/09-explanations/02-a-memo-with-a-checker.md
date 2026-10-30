[Sentinel-SME guide](../README.md) › Part 9: Explanations

# 9.2 A memo that can't fudge the numbers

In [the last chapter](01-reasons-from-the-model.md) we turned the model's arithmetic into reasons
Priya can read. Credit teams usually want one more thing: a short **credit memo** for the file,
with a summary, the key risks, the mitigants, a suggested action (approve, approve with conditions,
reduce the limit, decline, or refer to a senior analyst) and a date to review again. Writing those by
hand for every customer takes time. A large language model can draft one in seconds.

## The trouble with LLMs and numbers

LLMs are fluent, and occasionally wrong in exactly the way that matters in credit. £1.2m becomes
£12m. 8.3% becomes 83%. A date appears from nowhere. The sentence around the mistake reads
beautifully, which makes it easier to miss. Making things up like this is often called
**hallucination**. In a memo that a credit committee will read, one wrong figure can mislead a real
decision.

## Keeping the writer on a short leash

So the LLM gets only a **fact sheet**: the company's figures, its PD curve, its band and its reason
sentences, nothing else. It is told plainly that it summarises evidence for a human and does not
make the decision. The model is **gpt-oss-120b**, an open-weight model (its trained weights are
published for anyone to use), running on **Groq's** free tier.

We reach it through **LiteLLM**, a library that gives many LLM providers one common interface. Our
code asks for a role name like "reasoning-large" rather than a specific model, and a small settings
file maps that name to a provider and lists fallbacks if it's busy. Swapping providers is a
configuration change, not a code change. Every reply is also saved on disk, so rerunning an
evaluation doesn't spend the free daily quota twice.

## The checker: code, not another LLM

A common pattern is to ask a second LLM to judge the first. But a judge LLM is itself a guess. The
property we need ("no number that isn't in the evidence") can be checked mechanically, so we check
it mechanically. A **numeric checker**, written in ordinary code, does four things:

1. **Extracts** every number in the memo, by type: money (£1.2m, £45k), percentages, multiples
   (0.75×), dates, years and counts ("94 days").
2. **Collects** the fact sheet's numbers, typed the same way. A PD of 0.0834 may be written as 8.3%;
   a reason saying "94 days after the deadline" makes 94 a fair number to quote.
3. **Matches** each memo number to a fact **within the precision it was written with**. "£1.2m"
   allows roughly ±£60k, so a true £1,234,000 passes and £12m fails.
4. **Retries or flags.** If anything fails, the LLM is asked to rewrite, told exactly which numbers
   were wrong, at most twice. If it still fails, the memo is returned **flagged**, with the doubtful
   sentences highlighted in the console. It is never hidden, and never shipped as if it were fine.

Think of a sub-editor at a newspaper who checks every figure in an article against the source
spreadsheet before it goes to print, and doesn't care how well it is written.

> **A bump on the road:** at first the checker flagged *correct* figures, because LLMs write numbers
> in many styles: "31 Mar 2025", "£4.0 m" with an unusual space, "down 8%" where the fact sheet
> said "−8%", "3.67 times". Each became a test and a fix. Then it caught a real, systematic error.
> Small companies report small numbers, such as net assets of £327. The LLM kept assuming accounts
> were in thousands and wrote "£327k". The checker flagged every single one. One line added to the
> prompt ("money values are exact pounds, never thousands") took fully verified memos from 17 out of
> 25 to **25 out of 25**. The lesson: a good checker doesn't only catch mistakes; it shows you the
> pattern behind them, so you can fix the cause.

## Tested on 25 real companies

We generated memos for 25 randomly chosen active companies with the improved prompt. All 25 were
fully verified: 24 were clean on the first draft and one after a single correction. All 340 figures
across the 25 memos were traced back to the fact sheet. The console shows this as a green line
above each memo, such as "All 18 figures traced to the model's evidence".

## The checker's limits

It checks *numbers*, not reasoning. It checks sizes, not signs: "net assets of £1.2m" for a value of
minus £1.2m would pass, which is why the prompt asks for the words "net liabilities" in that case. A
memo could quote true figures and still draw a questionable conclusion. That's why a person reads
the memo, and why the score comes from the model, never from the memo. Memos can also be switched
off entirely without affecting scoring.

*Want the details? See `walkthrough/09-explanations-and-memo/02-memo-and-numeric-checker.md` and
`docs/adr/0006-deterministic-memo-checker.md`.*

So far: Priya gets a score, a band, a curve, reasons, and a memo whose every figure has been
checked. In Part 10 we make all of this available live, for any UK company, through an API.

**Next →** [10.1 Scoring any company, live](../10-serving/01-scoring-any-company-live.md)
