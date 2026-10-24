# 01: What counts as failure (and what does not)

**File:** `src/sentinel/labels/outcomes.py` · **Tests:** `tests/unit/test_labels.py`

## What it is
For every company we observe, we need to know what happened next, and when. There are
three possible answers:

| Outcome | Meaning | Example |
|---|---|---|
| **1. Insolvency** | A formal procedure for a company that can't pay its debts | Administration, creditors' voluntary liquidation, a court winding-up order, a CVA, receivership |
| **2. Solvent exit** | The company leaves the register *without* failing | The owner retires and has it struck off; a members' (solvent) liquidation |
| **0. Still going** | Neither happened before our data ends (1 October 2026) | — |

## Why two kinds of "leaving"
A credit model that treats a tidy retirement as a failure learns nonsense, and one that
ignores closures overstates risk: a company that has already closed can never go insolvent.
This is called **competing risks**. Each company can leave in one of two ways, and whichever
happens first ends its story.

**Analogy:** a marathon where runners can finish *or* drop out to catch a train. If you only
count finishers, train-catchers look like they're still running forever; if you count them
as injured, injury rates look terrible. You record *how* each runner left.

## Where the dates come from
1. **The Gazette** (best): the publication date of the first appointment notice:
   administrators, liquidators in a creditors' liquidation, or a winding-up order.
2. **The register** (fallback): if no Gazette notice matched, the first snapshot showing a
   status like "Liquidation". The date is the midpoint between that snapshot and the one
   before, so it is accurate to within a few months.
3. **Solvent exits:** the company disappears from the register (date = midpoint of the
   snapshot gap), or a *members'* liquidation is gazetted.

## The trap we found: "Liquidation" can mean solvent
The register's "Liquidation" status covers **both** creditors' liquidations (insolvent) and
**members'** liquidations (a solvent company wound up, often to distribute retained profits
tax-efficiently). They are about a third of all liquidations. So the Gazette's
members'-liquidation notices are harvested too: if one explains the status, the company is a
**solvent exit**, not a failure. Without this, a third of "failures" would be healthy
companies.

Two smaller rules:
- "Live but Receiver Manager on at least one charge" is a receiver over a single asset
  (often a property): the company trades on, so it is **not** an insolvency event.
- A winding-up **petition** is a creditor's demand, often paid or dismissed. It is a
  powerful *feature*, never the label.

## How to run
```bash
uv run pytest tests/unit/test_labels.py -v
```

## What you should see
The synthetic-register test walks eight companies through every rule: a Gazette event, a
register-only event, a strike-off, a solvent liquidation, a company still going, an
insolvency that beat its strike-off, an event before t0 (ignored), and a property receiver
(not insolvency).
