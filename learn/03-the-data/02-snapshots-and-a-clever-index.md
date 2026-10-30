[Sentinel-SME guide](../README.md) › Part 3: The data

# 3.2 Snapshots and a clever index

In [the last chapter](01-free-data-fetched-politely.md) we built a polite, crash-proof downloader.
Now we point it at Companies House, which gives us two different things: copies of the whole
company register, and a monthly archive of every company's accounts.

## The register, photographed over time

Every month Companies House publishes one file listing **every** company in the UK: its status
(active, in liquidation, dissolved), when it was set up, its industry code, its registered
postcode, when its next accounts and yearly confirmation statement are due, and how many loans
are secured on its assets. Lenders register these **charges** when they want a claim over a
company's property if it fails to repay.

There is a catch: Companies House only keeps the latest file online. Luckily the **Internet
Archive**, a non-profit library of the web, saved earlier copies byte for byte. We use 11 of them,
from 2020 to 2026, each listing between 4.5 and 5.7 million companies.

Why go to the trouble of old copies? Because "accounts overdue" in today's file tells us nothing
about how Brightwell looked in May 2024. Using the copy dated on the day we care about keeps us
honest about time, which becomes the big theme of Part 4. Comparing two copies also shows who
left the register between them, and whose status turned to "Liquidation". It's like a class
photo taken every few months: lay the photos side by side and you can see who joined, who left,
and who started looking unwell.

Each register file arrives as a ZIP of about 470 MB that unpacks to a 2.5 GB spreadsheet-style
text file (a **CSV**). We never load that into memory. Instead **Polars**, a fast table library
we'll meet properly in Part 5, reads it in a streaming way and writes a **Parquet** file of about
150 MB. Parquet stores data column by column, compressed, with each column's type remembered.
Think of a library that shelves books by subject: if you only need history, you walk to one shelf
instead of searching the whole building.

## A 4 GB file, read from its last page

The accounts are trickier. Each month Companies House publishes one ZIP containing every set of
accounts filed electronically that month, 2 to 4 GB each. We need two things from them: for
**every** company, *when* it filed accounts and for which year-end (late filing turns out to be the
strongest warning sign for small firms), and for a **sample** of companies, the numbers in one
document. Downloading all the archives would mean about 250 GB.

Here is the trick. A ZIP file keeps its table of contents at the **end**, listing every file's
name, size and exact position inside the archive. And web servers can send part of a file on
request, an **HTTP range request**: "please send me bytes 2,301,000,000 to 2,330,000,000 only".
So we ask for the archive's size, read its last few kilobytes to find the table of contents,
and download only that: about 30 MB instead of 2.3 GB.

The file names inside are wonderfully informative. Each one contains the **company number** and
the **balance-sheet date**, and the archive's month tells us when the accounts were filed. That
alone gives us the filing behaviour of every company: more than 21 million filings. Later, when we
want one company's actual accounts, a single range request fetches its document from the stored
position: about 8 KB instead of the whole archive.

It's like wanting one article from an encyclopaedia. Instead of buying all twenty volumes, you
photocopy the index at the back, then ask the librarian for page 4,512 only.

```
4 GB monthly archive
┌──────────────────────────────────────────────┬─────────────┐
│  thousands of accounts documents              │  table of   │
│  (fetch one: ~8 KB by range request)          │  contents   │
└──────────────────────────────────────────────┴─────────────┘
                                                  read this
                                                  (~30 MB)
```

## Dated to the month

One subtlety shapes later decisions. The archive tells us the *month* a set of accounts was filed,
not the day. So we judge lateness by month (filed after the month in which the deadline fell), and
we treat a filing as known only from the **end** of its month. That is a cautious choice: it can
never pretend we knew something earlier than we could have.

For Brightwell, the index shows its last two sets of accounts arriving after the deadline month.
That single fact, available for every company in the country, will matter a lot.

> **A bump on the road:** partway through the series, the addresses changed. Older monthly files
> live in an `/archive/` folder, but from January 2025 they sit at the top of the site instead.
> The project keeps both address patterns and the switch-over date in a settings file,
> `configs/sources.yaml`, rather than burying them in the code. The lesson: anything outside your
> control, like another organisation's web addresses, belongs in configuration, where it is easy
> to see and change.

*Want the details? See `walkthrough/02-data-sources/02-register-snapshots.md` and
`03-accounts-index.md`.*

So far: we have the register as it looked on 11 dates and the filing history of every company,
without downloading 250 GB. Next, we open one set of accounts and read the numbers out of it.

**Next →** [3.3 Reading the accounts](03-reading-the-accounts.md)
