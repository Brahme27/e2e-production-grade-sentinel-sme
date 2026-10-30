[Sentinel-SME guide](../README.md) › Part 2: Setting up the workshop

# 2.3 Settings, secrets and logs

In [the last chapter](02-python-uv-and-the-lock-file.md) we installed Python and made sure every
machine gets the same libraries. Now two quieter questions. How does the program know *where* it
is running and *how* to behave there? And when something happens, how do we find out later what
it was? The answers are settings and logs.

## The same code, everywhere

Sentinel-SME will run in several places: on your laptop, inside Docker containers, and one day on
AWS. On the laptop the data folder sits inside the project; inside Docker it is `/data`. On a
laptop the database is a small file; in Docker it is a proper Postgres server with an address and
a password.

If those details were written into the code, we would need a different copy of the code for every
place. Instead, we follow a rule most modern services follow: **the code stays the same, and only
the settings change.** Settings arrive from the outside, through **environment variables**. An
environment variable is a named value that the operating system hands to a program when it
starts, like a note slipped under the door: "tonight, the log level is DEBUG".

## One settings class that checks everything

All of Sentinel-SME's settings live in one place: a small class that lists each setting, its type
and its default, from the log level and the folders for data and models to the database address
and the secret keys.

We build it with **pydantic-settings**. It reads environment variables, converts them to the
right type, and checks them. If someone sets the log level to `LOUD`, the program refuses to start
and says why, instead of misbehaving an hour later. We call that **failing fast**. pydantic is the
same validation library FastAPI uses (Part 10), so it is a natural fit; doing this by hand with
Python's `os.environ` would mean fiddly conversion code and no checks at all.

Every variable carries the prefix `SENTINEL_`, for example `SENTINEL_LOG_LEVEL=DEBUG`. The prefix
stops our settings from clashing with other programs on the same machine that might also want a
variable called `LOG_LEVEL`.

## Secrets never live in code

A **secret** is anything that grants access: an API key, a database password. Sentinel-SME has a
few, and every one of them is optional on a laptop:

- `SENTINEL_API_KEY` protects our own API (Part 10), so only callers who know it get in.
- `SENTINEL_GROQ_API_KEY` lets the system call a free hosted language model to write credit memos
  (Part 9).
- `SENTINEL_ALERT_WEBHOOK_URL` lets it post watchlist alerts to a Slack or Teams channel (Part 11).

Notice what is *not* on that list: the data. Every source we download is free and needs no
account, so the whole data pipeline and every test run without any key at all.

Secrets follow a strict rule: **they never appear in the code and never enter Git.** On a laptop
they live in a file called `.env`, which `.gitignore` keeps out of Git. In the cloud they live in
AWS Secrets Manager. To show newcomers which variables exist, we commit a harmless copy called
`.env.example`, with the names and empty values. A small detail makes that safe: a blank value
means "not set", never "the key is an empty string".

One more layer of protection: each key is stored in a special type that hides itself, so if
anyone prints or logs the settings, the key shows up as `**********`. A test keeps it that way.

> **Try it:** copy `.env.example` to `.env` (`cp .env.example .env` on Mac or Linux, `copy` on
> Windows). Open `.env` and you'll see the variable names waiting for values. Everything except
> the credit memo and the chat alerts works with them left blank.

## A diary you can search

Now the second question: what happened? A program's diary is its **log**. Beginners write logs
with `print("done")`. That's fine for a quick script and useless for a real service.

Picture the night-long download of insolvency notices in Part 3. Next morning you want to know
which months were fetched, how many notices each had, and whether any request was retried. That
only works if logs are **structured**: each line is a set of named fields (the month, the
category, the count) rather than a sentence a human has to read.

We use **structlog**, the most popular structured-logging library for Python. On your laptop it
prints friendly, coloured lines that are easy to read while developing. Inside Docker one setting
(`SENTINEL_LOG_JSON=true`, already set in our images) switches it to JSON, one object per line,
which log tools can index and search by any field. Every line automatically gets a timestamp in
UTC and a level such as `info`, `warning` or `error`.

> **A bump on the road:** our logging file is called `log.py`, not `logging.py`. Python already
> has a built-in module named `logging`, and a file with the same name right next to it confuses
> both people and tools about which one is meant. Small naming choices can save hours.

*Want the details? See `walkthrough/01-environment-setup/04-configuration-and-secrets.md`,
`05-logging.md`, and `src/sentinel/config.py`.*

So far: the project reads its settings from outside, keeps its secrets safe, and keeps a
searchable diary. Next, we put up the safety nets that catch our mistakes automatically.

**Next →** [2.4 Safety nets](04-safety-nets.md)
