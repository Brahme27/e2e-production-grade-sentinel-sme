[Sentinel-SME guide](../README.md) › Part 2: Setting up the workshop

# 2.2 Python, uv and the lock file

In [the last chapter](01-a-home-for-the-project.md) we made a folder, started Git and chose a
layout. Now we need Python and the libraries our project depends on. This sounds like the easiest
step. In practice it is where many projects quietly go wrong, so it's worth understanding
properly.

## "It works on my machine"

This is the oldest complaint in software. You install a library today, a colleague installs it
next month, and you get different versions. The code behaves differently, and nobody knows why.
The same thing happens between your laptop, the automated build server and the Docker container
that runs in production.

We solve it with two ideas: a separate environment for each project, and a lock file.

## A separate environment for each project

A **virtual environment** is a private copy of Python, with its own set of installed libraries,
that belongs to one project only. Think of a tiffin box with separate compartments: the dal
doesn't leak into the rice. Without it, every project on your laptop shares one pile of
libraries, and upgrading one for project A can quietly break project B.

Ours lives in a hidden folder called `.venv/` inside the project. Git ignores it, because any
machine can rebuild it in a few seconds.

## The ID card and the lock file

Two files describe what the project needs.

**`pyproject.toml`** is the project's ID card. It holds the name and version, the Python version
we accept, the libraries we depend on, and the settings for every tool. Sentinel-SME sorts its
libraries into groups, and the split is worth noticing:

- **Runtime**: what the service needs to run at all: the web framework, the settings and logging
  libraries, the table tools (Polars, DuckDB) and the database drivers.
- **serve**: what the API needs to load the trained model and score a company (LightGBM, the
  glass-box model, the survival library).
- **llm**: the library that talks to language models, for the credit memo.
- **ml**: everything in *serve*, plus what we need only to *train*: the settings search, the
  experiment notebook, an extra survival library.
- **ops**: the scheduler and the drift reports that run behind the scenes.
- **dev**: what we need to *build and check* the code: tests, linters, the type checker.

Why split them? In Part 13 we build two Docker images from these groups. The API image gets
runtime, serve and llm, and nothing else. A smaller image starts faster, downloads faster, and
has fewer libraries that could contain a security hole. Training tools have no business in a
service that only needs to score companies. On your laptop, uv installs every group, so you can
do everything.

**`uv.lock`** is the lock file. It records the *exact* version of every library, and of every
library those libraries depend on. If `pyproject.toml` is a shopping list that says "rice", the
lock file says "this brand, this variety, this pack size". Everyone who installs from it, whether
a teammate, the build server or Docker, gets an identical setup.

## Picking uv over the alternatives

**uv** is the tool that does all of this. Not long ago you needed several tools: one to install
Python versions, one to make virtual environments, one to install libraries, and another to lock
versions. uv does all four, and it is 10 to 100 times faster than the classic installer, pip. It
has quickly become the default choice for new Python projects. The alternatives (pip with venv,
conda, Poetry) all work, but they either need several tools glued together or are noticeably
slower.

## Python 3.12, when 3.14 exists

Brand-new Python versions take months to be supported by heavy machine-learning libraries.
LightGBM, the survival libraries and many others need to publish builds for each new version.
Python 3.12 is the mature choice that every library we need supports. The project pins it in a
tiny file called `.python-version`, and `pyproject.toml` refuses any other version. uv downloads
that exact Python automatically, so we never touch the Python installed on the laptop itself.

> **Try it:** run `uv sync`. The first time, uv downloads Python 3.12 and installs everything
> listed in `uv.lock`, which takes a little while. After that it finishes in about a second.

You'll see `uv run` in front of almost every command in this guide. It means "run this inside the
project's own environment".

## Adding libraries as we go

We didn't list every library on day one. Each part of this guide adds only what it needs: the
accounts reader arrives with the parser, the survival libraries with the survival models, the
scheduler with the schedules. It keeps every step small enough to understand, and when something
breaks, you know which change caused it.

*Want the details? See `walkthrough/01-environment-setup/02-python-and-uv.md` and the
`[dependency-groups]` section of `pyproject.toml`.*

So far: every machine can now build the same Python setup. Next, we teach the project to read its
settings and secrets from outside the code, and to keep a proper diary.

**Next →** [2.3 Settings, secrets and logs](03-settings-secrets-and-logs.md)
