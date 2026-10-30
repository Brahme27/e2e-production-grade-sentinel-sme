[Sentinel-SME guide](../README.md) › Part 10: Serving

# 10.2 The API, watchlists and Postgres

In [the last chapter](01-scoring-any-company-live.md) we learned to score any company live. Now we
give that ability a front door, so the web console and other systems can use it, and we add the
feature credit teams use every week: a watchlist.

## One front door: the API

An **API** (application programming interface) is a set of agreed requests one program can make of
another. Think of a restaurant's order window: you don't walk into the kitchen; you hand over an
order in an agreed form, and food comes back. Our API answers requests such as:

- *search* for a company by name or number;
- *score* a company: PD, band, risk curve, reasons, key figures and filing record;
- *explain* a company: the reasons on their own;
- *memo*: a checked credit memo;
- *portfolios*: create, view and rescore watchlists, and list who moved band;
- *model card* and *report*: the headline numbers the console's Model page shows.

We build it with **FastAPI**, a modern Python web framework. You describe each request with type
hints, and FastAPI checks incoming data against them (using pydantic, from Part 2) and writes an
interactive documentation page for free. Older frameworks such as Flask or Django work well, but
leave more of that checking and documenting to you.

## Locks on the door

All the company and watchlist endpoints need a secret **API key** in each request. The console adds
it on its own server, so the key never reaches anyone's browser (Part 12). Each caller may make 600
requests a minute, and only 10 memo requests a minute, because each memo can mean three LLM calls.
Go over the limit and the API politely answers "too many requests, try again in a moment". This is
called **rate limiting**, and it stops one runaway script from starving everyone else or burning
the free LLM quota.

Three more endpoints serve the people who run the system. `/health` answers "is the program alive?".
`/ready` answers "can it actually score?", and says **not ready** until the model and the serving
store have loaded. `/metrics` reports counts and timings for the monitoring in Part 11.

## Watchlists, and who moved

Priya doesn't look up one customer; she has hundreds. So she uploads a **watchlist**: one line per
customer, with its company number and how much it owes or could owe her (its **exposure**).
Brightwell goes in with £40,000. Each scoring run stores every company's PD and band, and the list is
shown riskiest first, with each company's **expected loss**: PD × exposure × 70%. The 70% is a stated
assumption about how much of an unsecured trade debt is lost when a customer fails.

Comparing the latest two runs shows **band migrations**: which companies moved band, and how far. A
company jumping **two or more bands** (say, low to high, or watch to critical) is an **alert**, and
the weekly job in Part 11 posts it to the team's Slack or Teams channel. A weather service works the
same way: one forecast is useful, but what you act on is "this town moved from yellow to red since
yesterday".

A word on that word. In many projects "migrations" means scripted changes to a database's structure.
Here it means companies moving between bands. Our database tables are few and simple, and are created
when the program starts.

## Where the watchlists live

Watchlists, runs and scores need a real database, one that keeps data safe while several people and
jobs use it at once. We talk to it through **SQLAlchemy**, Python's standard toolkit for SQL
databases, so the same code works with two of them. On a laptop it uses **SQLite**, a database in a
single file with nothing to install. In Docker and on AWS it uses **PostgreSQL** (Postgres), a full
database server and the industry's favourite open-source choice.

> **A bump on the road:** every test passed, then the first end-to-end run in Docker failed the
> moment it created a watchlist. The cause was a **foreign key**: a rule that a row pointing at another
> table must point at something that exists (a scoring run must belong to a real watchlist). Postgres
> enforces those rules strictly; SQLite, by default, quietly ignores them. Our code was saving rows in
> an order Postgres refused, and the SQLite tests never noticed. Now SQLite is told to enforce foreign
> keys too, and a test fails without the fix. The lesson: test against rules as strict as production's,
> or production will find the bug for you.

> **Try it:** run `uv run poe api` and open `http://localhost:8000/docs` in a browser. You'll see every
> endpoint, ready to try. Until a model has been trained and the serving store built, `/ready`
> reports not ready, which is exactly what it should do.

*Want the details? See `walkthrough/10-serving-and-api/03-api-and-portfolios.md`, `src/sentinel/api/`
and `src/sentinel/portfolio.py`.*

So far: there is one secure front door to everything, and Priya's customers sit on a watchlist that
knows who moved. Next, we make sure the data, the scores and the alerts keep flowing without anyone
pressing a button.

**Next →** [11.1 Jobs on a timetable](../11-keeping-it-running/01-jobs-on-a-timetable.md)
