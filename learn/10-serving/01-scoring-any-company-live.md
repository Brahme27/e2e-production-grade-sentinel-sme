[Sentinel-SME guide](../README.md) › Part 10: Serving

# 10.1 Scoring any company, live

In [the last chapter](../09-explanations/02-a-memo-with-a-checker.md) we finished the "brain":
scores, bands, curves, reasons and checked memos. So far, all of it ran inside training, on our
sample. Now Priya needs to type in **any** UK company, today, and get an answer in a fraction of a
second. Running a model for real users is called **serving**, and it brings new problems.

## A card index for 5 million companies

To score a company we need its latest register entry, the entry before that (to spot changes), its
filing history and any Gazette notices. Searching the whole data lake for one company each time
would be far too slow. So once a month we build a **serving store**: one file,
`serving.duckdb`, holding exactly what live scoring needs:

| Table | About how many rows | Used for |
|---|---|---|
| Latest register | 5.7 million | status, due dates, charges, industry, names for search |
| Previous register | 5.7 million | spotting "office moved", "new charge" |
| Accounts index | 25 million | every filing since 2018, with where each document sits in its archive |
| Gazette notices | 250 thousand | petitions and events |
| Bank Rate | 258 | the economic background |

**DuckDB** is a database that lives inside a single file and runs inside our own program, with no
separate server to install or keep running. Think of it as a spreadsheet's big, fast cousin built
for analysis. Building the store, it sorts 25 million rows by company number while spilling
overflow to disk, so it fits inside a 2 GB memory limit. Because the rows are sorted, a look-up
skips almost the whole file and reads only a few kilobytes. It's like a card index sorted by
surname: to find one person you don't read the whole drawer, you go straight to the right tab.

Why not Postgres here, the database we use for watchlists in the next chapter? Postgres is built for
many users changing small records at once. The serving store is the opposite: rebuilt once a month,
then only read. A sorted file suits that perfectly and costs nothing to run.

## Priya looks up Brightwell

```
look up rows ─► build features ─► fetch latest accounts ─► score ─► answer
 (DuckDB file)   (same code as      (one ~8 KB range        (PD, band, curve,
                  training)          request, then cached)    reasons, fact sheet)
```

1. **Look up** Brightwell's rows in the serving store.
2. **Build its features** as of the store's date.
3. **Fetch its latest accounts.** The index says exactly where its document sits in Companies
   House's monthly archive, so one small range request (about 8 KB) gets it. It's parsed and saved,
   so the next look-up is instant. If the fetch fails, Brightwell is still scored from its
   behaviour, and the answer says the balance sheet was missing.
4. **Score:** model, then calibrated PD, then the band for its industry, then the risk curve, then
   the reasons.
5. **Answer**, with a fact sheet the memo writer may quote.

A good receptionist does the same: pulls your file, phones the lab for your latest results if
they're not in it yet, then hands the doctor one page.

Scoring live, rather than keeping a pre-scored list, means any UK company can be looked up, and a
filing made yesterday is used today. The cost is a short wait the first time a company is seen.
Measured on a laptop, 95% of look-ups for companies already seen took under 110 milliseconds, and
first look-ups that fetch the accounts live took under 180.

## The same recipe, twice

The most important design choice here is invisible. Step 2 uses **exactly the same feature
functions** as training did in Part 5, applied to one company. That prevents **training/serving
skew**: the quiet bug where the live system computes a fact slightly differently from how the model
learned it, so the model sees something it never trained on. It's like a cook who tastes a dish
made from one recipe, then serves customers from a slightly different one.

> **A bump on the road:** we had exactly this bug, and didn't know it. Training looked back over a
> fixed window of filing history, but live scoring was quietly using each company's *full* history.
> A code review, prompted by the drift findings in Part 4, spotted the mismatch. The fix was to
> apply the window *inside* the shared feature function, so training and serving can't differ
> again. The lesson: sharing code between training and serving only protects you if every rule
> lives in the shared part.

*Want the details? See `walkthrough/10-serving-and-api/01-the-serving-store.md`, `02-live-scoring.md`
and `docs/adr/0004-no-feature-store.md`.*

So far: any UK company can be scored live in a fraction of a second, with the same feature code
training used. Next, we put a proper front door on it, and give Priya a watchlist.

**Next →** [10.2 The API, watchlists and Postgres](02-the-api-and-watchlists.md)
