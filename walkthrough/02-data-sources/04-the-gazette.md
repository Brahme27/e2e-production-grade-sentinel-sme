# 04: The Gazette: official notices that tell us who failed, and when

**Files:** `src/sentinel/ingest/gazette.py`, `src/sentinel/features/gazette.py`

## What it is
The Gazette is the UK's official public record. When a company enters administration or
liquidation, the appointment must be published there, with the date and (usually) the
company number. That makes it the most reliable free source of **insolvency events**.

## What we harvest, and what we deliberately leave out
| Category | Used as |
|---|---|
| Appointment of administrators; administration orders | event (administration) |
| Creditors' voluntary liquidation: appointment of liquidators | event (insolvent liquidation) |
| Winding-up orders | event (compulsory liquidation) |
| Appointment of receivers / administrative receivers | **not harvested**: 13 notices in 8 years were not worth ~180 slow requests; the register's receivership status catches these |
| Petitions to wind up; dismissed petitions | **feature only**: a creditor's demand, often paid or dismissed |
| Members' voluntary liquidation: appointment of liquidators | **solvent exit** (the competing event), never insolvency |

## Being polite costs a night
The Gazette's robots.txt asks for 10 seconds between requests. Its feed returns at most 100
notices per page, so ~2,600 pages take about 7–9 hours. We accept that: the harvest runs in
the background, every page is cached, and a stopped run resumes.

## Matching notices to companies
The feed shows a short snippet of each notice. Appointment notices start with "Company
Number: 12345678", so 96–100% match directly. Winding-up petitions often put the number
later, so only ~64% do. The rest are matched on a **normalised name** ("The Acme Widgets
Limited" → "ACME WIDGETS LTD") against the register, but **only if exactly one company has
that name**. Ambiguous names stay unmatched rather than guessed.

**Analogy:** reading the official announcements board each day and noting which companies
were placed in administration, ignoring the notices about solvent retirements.

## How to run
```bash
uv run python -m sentinel.ingest.gazette   # 7–9 hours; resumable
```

## What you should see
`gazette_window category=cvl month=2023-03 total=2148` lines, then
`data/bronze/gazette/notices.parquet` and a matching summary when the dataset is built.
