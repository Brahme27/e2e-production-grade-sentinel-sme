[Sentinel-SME guide](../README.md) › Part 2: Setting up the workshop

# 2.1 A home for the project

In [Part 1](../01-the-idea/03-the-toolbox.md) we understood Priya's problem and opened the
toolbox. Now we start building, where every real project starts: with an empty folder. This part
is like setting up a workshop before making furniture; every later step stands on it. If you've
read the CrediSure guide, this part will feel familiar, but we'll still explain everything.

## A folder and a time machine

We create the project folder and turn it into a **Git repository**. Git is a time machine for
your code. Each time you save a meaningful step, you make a **commit**: a snapshot with a short
message such as "add the accounts parser". Later you can look at any snapshot, compare two of
them, or undo a change that went wrong.

Why bother on day one? Because in industry, nothing exists unless it is in Git. Code review,
automated checks and deployments are all built on top of it. We make one commit per small chunk
of work, so the history itself tells the story of how the project was built. GitHub, where the
project lives online, is a website that hosts Git repositories so others can see them and
automated checks can run.

> **Try it:** inside the project folder, run `git log --oneline` to see the history, one line per
> commit, newest first. Scroll to the very bottom and the first commit says the project was
> scaffolded from the project template. Then run `git status`: it lists files that have changed
> since the last commit.

## Two small files that prevent big accidents

The first file we write is `.gitignore`. Think of it as the list of things you never pack in a
suitcase. Git will pretend these files don't exist:

- **Secrets**, like the `.env` file that holds API keys. A key pushed to GitHub by mistake can be
  found and abused by bots within minutes.
- **Data**. Our data runs to many gigabytes, far too big for Git, and every byte of it can be
  downloaded again from the public sources by a script.
- **Things a tool can rebuild**: trained models, experiment logs, the Python environment, caches.
- **Cloud state files** from Terraform (Part 13), which can contain details about cloud resources
  that should stay private.

The second file is `.gitattributes`, and it solves a strangely common problem. Windows ends each
line of text with two invisible characters, while Linux uses one. We write code on Windows, but it
runs on Linux inside Docker, where the wrong endings can break scripts for no visible reason. One
line makes Git store text the Linux way; a few more leave images, PDFs and data files alone.

## A tidy layout

Next, we decide where things go. At the top level, the project looks like this:

```
sentinel-sme/
├── src/sentinel/    ← the application code, as an installable Python package
├── tests/unit/      ← automated tests that check the code
├── tests/fixtures/  ← ten real company accounts the parser is tested on
├── pyproject.toml   ← the project's ID card and tool settings
└── uv.lock          ← the exact version of every library
```

Later parts add more neighbours, such as `data/` for the downloads, `configs/` for the list of
data sources, `artifacts/` for trained models, `reports/` for measured results, `frontend/` for
the web console and `infra/` for the cloud. Each one appears in the part that needs it.

### Code inside `src/`, on purpose

It looks like an extra folder for no reason, but it prevents a sneaky bug. If the code sat at the
top level, Python could import it straight from the folder you happen to be in. Your tests would
pass on your laptop even if the *installed* package were broken. With the **src layout**, tests
can only use the code the way Docker and real users will: as an installed package. If it works
in the tests, it works when installed.

### Organised by job, not by type

Inside `src/sentinel/`, the code is grouped by what it does for the business: `ingest/`
(downloading), `parse/` (reading accounts), `labels/` (who failed, and when), `features/`,
`models/`, `explain/` (reasons), `memo/` and `llm/` (the credit memo), `serving/` (live scoring),
`api/` and `monitoring/`. There is no folder called `utils` or `helpers`.

A hospital works the same way. It is organised into departments (radiology, pharmacy,
maternity), not into "all the scissors here, all the bandages there". When the rules for reading
accounts change, we open `parse/`, and everything about it is in one place. That's how big
codebases stay easy to find your way around.

## Starting from a template

One honest note: we didn't invent this setup from scratch. Most companies keep a **project
template**, a starter folder with the layout, settings and safety checks already wired up.
Sentinel-SME began as a renamed copy of the portfolio's template, so the next three chapters show
you a setup you'll see again and again.

*Want the details? See `walkthrough/01-environment-setup/01-project-folder-and-git.md`,
`03-project-layout.md`, and the project's `TEMPLATE_USAGE.md`.*

So far: we have a folder, a time machine, and a place for everything. Next, we install Python
itself, in a way that gives every machine exactly the same setup.

**Next →** [2.2 Python, uv and the lock file](02-python-uv-and-the-lock-file.md)
