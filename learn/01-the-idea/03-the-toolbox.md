[Sentinel-SME guide](../README.md) › Part 1: The idea

# 1.3 The toolbox

We have followed Brightwell through the finished system in [the last
chapter](02-following-one-company.md). Before we start building, let's open the toolbox. Don't
try to memorise anything here. This chapter is a map you can come back to, and every tool gets a
proper introduction in the chapter where we first pick it up.

## Three rules for choosing tools

Three rules guided every choice:

1. **Industry-standard.** We use tools you would find in a real company's job description, so
   what you learn here carries over.
2. **Free and laptop-friendly.** Everything runs on an ordinary laptop with 8 GB of memory and no
   graphics card. The data is free, and the only hosted service we call is a free language model.
3. **Added only when needed.** Each library joins the project in the part where we need it, so
   every step stays understandable.

It helps to sort the tools by the job they do, like the trades on a building site: foundations,
rooms, then electricity and water.

## The foundation (Part 2)

These tools don't predict anything. They keep the project tidy, repeatable and safe to change.

| Tool | Its job, in one line |
|---|---|
| **Python 3.12** | The language everything is written in |
| **uv** | Installs Python and libraries, and locks their exact versions |
| **pydantic-settings** | Reads settings and secrets from the environment, and checks them |
| **structlog** | Writes logs as searchable fields instead of loose sentences |
| **ruff** and **mypy** | Catch mistakes in the code before it runs |
| **pytest** and **hypothesis** | Run our automated tests, including tests with random inputs |
| **pre-commit** and **GitHub Actions** | Run all the checks automatically, on your laptop and on a clean machine |
| **poe** | Gives every command a short, memorable name |

## The data and the models (Parts 3 to 9)

This is the "brain" of the project: getting public data in, turning it into facts, learning from
them, and checking that what we learned can be trusted.

| Tool | Its job, in one line |
|---|---|
| **httpx** | Downloads files and web pages, politely |
| **lxml** | Reads the tagged numbers inside company accounts |
| **Polars** and **Parquet** | Reshape tables with millions of rows on a laptop, and store them compactly |
| **DuckDB** | A database in a single file that answers look-ups in milliseconds |
| **scikit-learn** | The classic models and the calibration step |
| **InterpretML (EBM)** | A "glass-box" model whose every curve you can read |
| **LightGBM** and **Optuna** | The strongest model, and an automatic search for its best settings |
| **lifelines** and **scikit-survival** | Survival models that answer "by when?" |
| **MLflow** | A lab notebook that records every training run |
| **LiteLLM** and **Groq** | Call a free, open language model to draft credit memos |

## The application and the platform (Parts 10 to 13)

These tools turn the brain into something people and other systems can use, and something a
company could run.

| Tool | Its job, in one line |
|---|---|
| **FastAPI** | The web API: the front door other systems call |
| **SQLAlchemy** and **PostgreSQL** | Store watchlists and scoring history in a proper database |
| **Prefect** | Runs jobs on a timetable, with retries and a history |
| **Evidently** | Draws a report when today's data drifts from the training data |
| **Prometheus** and **Grafana** | Collect live measurements and draw dashboards |
| **Next.js** | The web console a credit analyst uses |
| **Playwright** | Tests the console by clicking through it like a person |
| **Docker** and **docker compose** | Package everything so it runs the same everywhere |
| **Terraform** | Writes the AWS cloud setup as code (ECS Fargate, RDS) |

## A word on languages

The project uses two programming languages. **Python** does the data, the models and the API.
**TypeScript** (JavaScript with types) powers the web console, because that is what Next.js is
built on. Everything else (Docker files, Terraform files, the schedules) is configuration rather
than programming: it describes *what* we want, and the tool works out *how*.

> **A bump on the road:** the original plan named a popular "feature store" called Feast, a
> system that keeps a model's inputs in sync between training and live use. Looking closely, our
> problem was smaller than the tool: one kind of thing to describe (a company) and data that
> changes monthly. Feast would have added three moving parts and a second copy of every feature's
> definition. A sorted DuckDB file, plus the same feature code that training uses, did the job
> with less to go wrong. The lesson: a tool earns its place by solving a problem you actually have.

*Want the details? See the "Tech stack" section of the project's `README.md`, `pyproject.toml`,
and `docs/adr/0004-no-feature-store.md`.*

So far: we know the problem, the route, and the tools. Time to set up our workshop. In Part 2 we
create the project folder and the safety nets that every later step relies on.

**Next →** [2.1 A home for the project](../02-setting-up-the-workshop/01-a-home-for-the-project.md)
