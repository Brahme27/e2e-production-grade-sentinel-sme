[Sentinel-SME guide](../README.md) › Part 2: Setting up the workshop

# 2.4 Safety nets

Our workshop now has a folder, Python, and (from [the last chapter](03-settings-secrets-and-logs.md))
settings and a diary. One thing is missing: a way to catch mistakes *automatically*. People get
tired and forget things; checks that run by themselves don't. Here are five safety nets, each
catching something the others might miss.

## Net 1: ruff, the spell-checker for code

**ruff** reads the code without running it and flags problems: an import nobody uses, a variable
that was never defined, a pattern that often hides a bug, a password typed straight into the code.
It also formats the code consistently, so the formatter settles style arguments, not the loudest
reviewer. It replaces four older tools (flake8, black, isort and bandit) and is far faster.

## Net 2: mypy, checking the types

Python lets you pass anything anywhere. That's friendly for beginners and dangerous in a credit
system. Imagine one function returning a probability between 0 and 1, and another expecting a
percentage between 0 and 100. Nothing crashes; the risk scores are silently wrong.

**Type hints** are short labels in the code saying what kind of value goes where: "this is a
number", "this might be missing". **mypy** reads those labels and complains when something doesn't
fit, before the code ever runs. Its *strict* mode, which we switch on, makes every function declare
what it takes and what it returns.

## Net 3: tests, and the 80% rule

A **test** is a small program that checks a piece of our code does what it should. We use
**pytest**, the standard tool in Python. Each test has three steps: *arrange* the situation, *act*
by calling the code, and *assert* that the result is what we expected. It's like checking a recipe:
set out the ingredients, cook, taste.

The first tests are tiny: settings read environment variables correctly, logging works in both
styles, and a secret key never appears when settings are printed. They set the habit that every
chunk of work ships with tests. We also add **hypothesis**, which invents test inputs for you: you
state a rule ("any number written the UK way, such as 1,234,567, reads back as itself") and it
tries hundreds of random cases, hunting for one that breaks it.

How do we know there are enough tests? **Coverage** measures the percentage of code lines the tests
actually ran. Below 80%, the test run fails, which stops the familiar promise "I'll write tests
later". By the end, Sentinel-SME has 102 tests and 87% coverage, and none needs the internet or an
API key.

## Net 4: pre-commit, checks before every save

Checks you have to remember get skipped. **pre-commit** runs them for you: every time you type
`git commit`, ten checks run first, and if any fails, the commit is blocked. They tidy whitespace,
check config files, refuse any file over 1 MB (an accidental dataset or model), spot pasted private
keys, and run ruff and mypy at the exact versions in `uv.lock`.

The most important one is **gitleaks**, which recognises hundreds of kinds of API keys and
passwords. Once a secret reaches GitHub it is effectively public, even if you delete it later, so
gitleaks stops it before it enters Git history at all. You switch the hooks on once per copy of the
project with `uv run pre-commit install`.

## Net 5: CI, the neutral referee

Hooks run on *your* laptop, and a hurried person can skip them. **Continuous integration (CI)**
can't be skipped. Whenever code lands on the project's main line on GitHub,
or a change is proposed for review there, **GitHub Actions** starts a fresh Linux machine,
installs exactly what `uv.lock` says (failing if the lock file is out of date), and runs the lint,
a format check, the type check and the tests, offline and with no keys. A green tick or a red
cross appears next to the change, and in most companies nothing merges until it's green.

Later parts grow CI to four jobs, adding the web console, the cloud files and the Docker images.
It never rebuilds the data: that takes a night, so it runs on its own schedule.

## One name for every command: poe

These tools have long commands. **poe** (short for poethepoet) gives each one a short name, written
once in `pyproject.toml`: `poe lint`, `poe typecheck`, `poe test`, and `poe check`, which runs all
three in the order CI does. The classic tool for this, `make`, is missing on Windows, while poe is a
Python package that uv installs like any other. Later parts add tasks for the data (`ingest`,
`dataset`, `train`, `results`), the API (`api`) and Docker (`up`, `down`).

> **Try it:** run `uv run poe check`. You'll see ruff report that all checks passed, mypy report no
> issues, and pytest print the number of passing tests and the total coverage. Run `uv run poe` on
> its own to list every task.

*Want the details? See `walkthrough/01-environment-setup/06-code-quality-tools.md` to
`09-continuous-integration.md`, `.pre-commit-config.yaml` and `.github/workflows/ci.yml`.*

So far: our workshop is ready, with five safety nets under everything we build next. In Part 3 the
real work begins: fetching the free public data that will teach our models.

**Next →** [3.1 Free data, fetched politely](../03-the-data/01-free-data-fetched-politely.md)
