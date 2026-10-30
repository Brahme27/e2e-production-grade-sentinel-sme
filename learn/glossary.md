[Sentinel-SME guide](README.md) › Glossary

# Glossary

Every term in the guide, in plain words. The link takes you to the chapter where it is first
explained.

**Ablation**: an experiment that removes one part of a system (here, one group of facts) and measures
what changes. [6.3](06-the-models/03-what-the-evidence-is-worth.md)

**Accounting identity**: a rule a balance sheet must always obey, such as net current assets = current
assets minus creditors due within one year. Used to test the parser. [3.3](03-the-data/03-reading-the-accounts.md)

**Administration**: a formal insolvency procedure in which an administrator tries to rescue or sell
the business. [1.1](01-the-idea/01-a-suppliers-worry.md)

**ADR (architecture decision record)**: a one-page note of a decision, the reasons for it and what it
costs. [3.1](03-the-data/01-free-data-fetched-politely.md)

**API (application programming interface)**: an agreed set of requests one program can make of
another; our front door. [10.2](10-serving/02-the-api-and-watchlists.md)

**AUC**: the chance that the model ranks a randomly chosen failing company above a randomly chosen
survivor. 0.5 is a coin toss, 1.0 is perfect. [6.2](06-the-models/02-judging-fairly.md)

**Backtest**: checking past predictions once their outcomes are known. [11.2](11-keeping-it-running/02-watching-for-drift.md)

**Balance sheet**: a snapshot of what a company owns (assets) and owes (liabilities) on one date; the
difference is its net assets. [3.3](03-the-data/03-reading-the-accounts.md)

**Band migration**: a company moving from one risk band to another between two scoring runs. A jump of
two or more bands raises an alert. [10.2](10-serving/02-the-api-and-watchlists.md)

**Bronze, silver and gold layers**: data stages from parsed tables (bronze) to cleaned, point-in-time
tables (silver) to model-ready rows (gold). [5.2](05-features/02-building-it-on-a-laptop.md)

**Calibration**: correcting a model's scores so that "1%" really means about 1 in 100.
[8.1](08-trust/01-honest-probabilities.md)

**Censoring**: an unfinished story; a company still trading when the data ends.
[7.1](07-when-not-only-if/01-two-ways-to-leave.md)

**Challenger**: a newly trained model that must pass the promotion gate before replacing the champion.
[11.3](11-keeping-it-running/03-the-lab-notebook-and-the-gate.md)

**Champion**: the model chosen, on the validation year, to make the real scores.
[6.2](06-the-models/02-judging-fairly.md)

**Charge**: a lender's registered claim over a company's assets, securing a loan.
[3.2](03-the-data/02-snapshots-and-a-clever-index.md)

**CI (continuous integration)**: automated checks that run on a clean machine every time code is
pushed. Ours runs on GitHub Actions. [2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Commit**: a saved snapshot of the code in Git, with a short message describing the change.
[2.1](02-setting-up-the-workshop/01-a-home-for-the-project.md)

**Companies House**: the UK's official register of companies, where every company files its details
and accounts. [1.1](01-the-idea/01-a-suppliers-worry.md)

**Competing risks**: when something can end in more than one way (insolvency or a tidy closure), and
whichever comes first ends the story. [4.1](04-labels-and-time/01-what-counts-as-failure.md)

**Conformal prediction**: drawing lines on past cases the model wasn't trained on so that a stated
promise, such as "90% of failures flagged", holds for new cases like them. [8.2](08-trust/02-risk-bands-with-a-promise.md)

**Container**: a sealed package holding a program and everything it needs to run, built from an image.
[13.1](13-shipping-it/01-the-whole-stack-in-containers.md)

**Coverage (of tests)**: the percentage of code lines the tests actually ran. Ours must stay at or
above 80%. [2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Crawl delay**: the pause a website asks automated programs to leave between requests; 10 seconds for
the Gazette. [3.1](03-the-data/01-free-data-fetched-politely.md)

**CSV**: a plain-text, spreadsheet-style file with values separated by commas.
[3.2](03-the-data/02-snapshots-and-a-clever-index.md)

**Cumulative incidence curve**: the chance of insolvency by each point in time, allowing for companies
that close tidily first. [7.1](07-when-not-only-if/01-two-ways-to-leave.md)

**Data drift**: today's inputs looking different from the data the model learned from.
[11.2](11-keeping-it-running/02-watching-for-drift.md)

**Dissolution**: a company being removed from the register, often tidily and owing nothing.
[1.1](01-the-idea/01-a-suppliers-worry.md)

**Docker**: the standard tool for building and running containers.
[13.1](13-shipping-it/01-the-whole-stack-in-containers.md)

**Docker Compose**: one file that describes and starts several containers together.
[13.1](13-shipping-it/01-the-whole-stack-in-containers.md)

**DuckDB**: a fast analytical database that lives in a single file, with no server to run.
[10.1](10-serving/01-scoring-any-company-live.md)

**EBM (Explainable Boosting Machine)**: a glass-box model that adds up one readable curve per feature.
[6.1](06-the-models/01-the-model-ladder.md)

**ECE (expected calibration error)**: the average gap between predicted and actual failure rates
across ten groups of companies. [8.1](08-trust/01-honest-probabilities.md)

**Environment variable**: a named value the operating system hands to a program when it starts, used
for settings and secrets. [2.3](02-setting-up-the-workshop/03-settings-secrets-and-logs.md)

**Evidently**: an open-source library that writes a drift report with charts for every feature.
[11.2](11-keeping-it-running/02-watching-for-drift.md)

**Expected loss**: PD × exposure × loss given default; the average a lender should expect to lose on a
customer. [8.1](08-trust/01-honest-probabilities.md)

**Exposure**: how much a customer owes, or could owe, the lender or supplier.
[10.2](10-serving/02-the-api-and-watchlists.md)

**Failing fast**: refusing to start, with a clear error, when something is wrong, instead of
misbehaving later. [2.3](02-setting-up-the-workshop/03-settings-secrets-and-logs.md)

**FastAPI**: a modern Python framework for building APIs, with automatic checks and documentation.
[10.2](10-serving/02-the-api-and-watchlists.md)

**Feature**: one fact about a company on a landmark date, written as a number or category.
[5.1](05-features/01-describing-a-company.md)

**Foreign key**: a database rule that a row pointing at another table must point at something that
exists. [10.2](10-serving/02-the-api-and-watchlists.md)

**Gazette (The Gazette)**: the UK's official public record, where insolvency appointments must be
published. [1.1](01-the-idea/01-a-suppliers-worry.md)

**Git**: a time machine for code that records every saved step so it can be viewed, compared or
undone. [2.1](02-setting-up-the-workshop/01-a-home-for-the-project.md)

**gitleaks**: a check that recognises API keys and passwords and stops them from being committed.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Glass-box model**: a model whose workings you can read directly, as opposed to a black box.
[6.1](06-the-models/01-the-model-ladder.md)

**Gradient boosting**: building many small decision trees, each one correcting the mistakes of those
before it. [6.1](06-the-models/01-the-model-ladder.md)

**Hallucination**: an AI model stating something false, such as a wrong number, in fluent text.
[9.2](09-explanations/02-a-memo-with-a-checker.md)

**Hazard**: the risk of an event happening right now, given it hasn't happened yet.
[7.1](07-when-not-only-if/01-two-ways-to-leave.md)

**HTTP range request**: asking a web server for only part of a file, such as one document inside a
4 GB archive. [3.2](03-the-data/02-snapshots-and-a-clever-index.md)

**hypothesis**: a testing library that invents hundreds of inputs to try to break a stated rule.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Infrastructure as code**: describing cloud resources in text files kept in Git, instead of clicking
them together. [13.2](13-shipping-it/02-the-cloud-with-terraform.md)

**Insolvency**: a company being unable to pay its debts and entering a formal procedure such as
administration or liquidation. [1.1](01-the-idea/01-a-suppliers-worry.md)

**Isotonic regression**: a calibration method that fits a stair-step curve which may only go up.
[8.1](08-trust/01-honest-probabilities.md)

**iXBRL**: company accounts published as web pages with an invisible tag around every number.
[3.3](03-the-data/03-reading-the-accounts.md)

**Label**: the answer a model learns from; here, how and when each company's story ended.
[4.1](04-labels-and-time/01-what-counts-as-failure.md)

**Label-conditional conformal prediction**: conformal prediction with separate lines for companies that
failed and those that didn't, also called "Mondrian". [8.2](08-trust/02-risk-bands-with-a-promise.md)

**Landmark**: a date on which we look at every company using only what was known that day.
[4.2](04-labels-and-time/02-landmarks-and-no-peeking.md)

**Leakage test**: a test that changes or deletes everything after a landmark and checks the features
on the landmark don't move. [4.2](04-labels-and-time/02-landmarks-and-no-peeking.md)

**LightGBM**: a fast gradient-boosting library; our champion model.
[6.1](06-the-models/01-the-model-ladder.md)

**Liquidation**: an insolvency procedure in which a company's assets are sold to pay its creditors.
[1.1](01-the-idea/01-a-suppliers-worry.md)

**LiteLLM**: a library that gives many LLM providers one common interface, with fallbacks.
[9.2](09-explanations/02-a-memo-with-a-checker.md)

**LLM (large language model)**: an AI model that reads and writes text. Ours drafts credit memos.
[1.2](01-the-idea/02-following-one-company.md)

**Lock file**: a file (`uv.lock`) that records the exact version of every library, so every machine
installs the same thing. [2.2](02-setting-up-the-workshop/02-python-uv-and-the-lock-file.md)

**Logistic regression**: a model that gives each input a weight, adds them up and turns the total into a
probability. [6.1](06-the-models/01-the-model-ladder.md)

**Look-ahead leakage**: information from after the prediction date slipping into a model's inputs.
[4.2](04-labels-and-time/02-landmarks-and-no-peeking.md)

**Members' voluntary liquidation**: the orderly winding-up of a solvent company; a tidy exit, not a
failure. [4.1](04-labels-and-time/01-what-counts-as-failure.md)

**MLflow**: a lab notebook for machine learning that records every training run, its scores and its
model. [11.3](11-keeping-it-running/03-the-lab-notebook-and-the-gate.md)

**MLOps**: the work of keeping a model useful after launch: schedules, monitoring, retraining.
[11.1](11-keeping-it-running/01-jobs-on-a-timetable.md)

**Model card**: a document describing a model's purpose, data, performance, limits and proper use.
[14.2](14-the-finish-line/02-the-paperwork-a-bank-expects.md)

**Model risk**: the chance of loss or bad decisions because a model is wrong or misused.
[14.2](14-the-finish-line/02-the-paperwork-a-bank-expects.md)

**mypy**: a type checker that reads type hints and reports mismatches before the code runs.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Next.js**: a framework for building web apps on React; the console is built with it.
[12.1](12-the-console/01-the-credit-analysts-console.md)

**Numeric checker**: code that matches every number in an LLM's memo against the fact sheet.
[9.2](09-explanations/02-a-memo-with-a-checker.md)

**Open-weight model**: an AI model whose trained weights are published for anyone to use.
[9.2](09-explanations/02-a-memo-with-a-checker.md)

**Optuna**: a library that searches for a model's best settings, learning from each try.
[6.1](06-the-models/01-the-model-ladder.md)

**Out-of-time test**: judging a model on later years than it was trained on.
[6.2](06-the-models/02-judging-fairly.md)

**Parquet**: a compressed file format that stores tables column by column.
[3.2](03-the-data/02-snapshots-and-a-clever-index.md)

**PD (probability of default)**: here, the chance a company becomes insolvent in the next 12 months.
[1.1](01-the-idea/01-a-suppliers-worry.md)

**Playwright**: a tool that tests a web app by driving a real browser like a person.
[12.1](12-the-console/01-the-credit-analysts-console.md)

**poe (poethepoet)**: a task runner that gives every long command a short name, such as
`uv run poe check`. [2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Point-in-time correctness**: using, for each date, only data that was knowable on that date.
[4.2](04-labels-and-time/02-landmarks-and-no-peeking.md)

**Polars**: a fast, multi-core table library that can plan and stream work lazily.
[5.2](05-features/02-building-it-on-a-laptop.md)

**PostgreSQL (Postgres)**: a full, open-source database server; it stores watchlists and scores.
[10.2](10-serving/02-the-api-and-watchlists.md)

**pre-commit**: a tool that runs checks every time you commit, and blocks the commit if one fails.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Prefect**: a Python tool that runs jobs on a schedule, with retries and a run history.
[11.1](11-keeping-it-running/01-jobs-on-a-timetable.md)

**Prometheus and Grafana**: tools that collect live measurements and alerts (Prometheus) and draw
dashboards (Grafana). [11.2](11-keeping-it-running/02-watching-for-drift.md)

**Promotion gate**: the rule a new model must pass (calibration error at most 0.01, AUC no more than
0.005 worse) before replacing the champion. [11.3](11-keeping-it-running/03-the-lab-notebook-and-the-gate.md)

**Proxy (backend for frontend)**: the console's own server, which forwards allowed requests to the API
and adds the secret key. [12.1](12-the-console/01-the-credit-analysts-console.md)

**PSI (population stability index)**: a number measuring how far a feature's distribution has moved
since training. Above 0.25 means investigate. [11.2](11-keeping-it-running/02-watching-for-drift.md)

**pydantic-settings**: a library that reads settings from environment variables, converts them and
checks them. [2.3](02-setting-up-the-workshop/03-settings-secrets-and-logs.md)

**pyproject.toml**: the project's ID card: name, Python version, libraries and tool settings.
[2.2](02-setting-up-the-workshop/02-python-uv-and-the-lock-file.md)

**pytest**: the standard Python tool for writing and running tests.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Rate limiting**: capping how many requests a caller may make per minute.
[10.2](10-serving/02-the-api-and-watchlists.md)

**Ratio**: one figure divided by another, so companies of different sizes can be compared.
[5.1](05-features/01-describing-a-company.md)

**Reason codes**: the facts that pushed a company's risk up (drivers) or down (mitigants), as
sentences. [9.1](09-explanations/01-reasons-from-the-model.md)

**Repository (repo)**: a project folder tracked by Git, with its full history.
[2.1](02-setting-up-the-workshop/01-a-home-for-the-project.md)

**robots.txt**: a file in which a website tells automated programs what they may fetch and how fast.
[3.1](03-the-data/01-free-data-fetched-politely.md)

**ruff**: a very fast tool that finds likely bugs and style problems, and formats code.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Runbook**: a short guide for whoever operates the service: what each alert means and what to do.
[11.2](11-keeping-it-running/02-watching-for-drift.md)

**Sampling weight**: how many real companies one sampled row stands for (4 or 400 here).
[4.3](04-labels-and-time/03-sampling-and-weights.md)

**Secret**: anything that grants access, such as an API key or a password. Secrets never go in code or
Git. [2.3](02-setting-up-the-workshop/03-settings-secrets-and-logs.md)

**Serving store**: the single DuckDB file holding what live scoring needs, rebuilt monthly.
[10.1](10-serving/01-scoring-any-company-live.md)

**SHAP**: a way of sharing out a model's prediction fairly among the facts that produced it, based on
Shapley values from game theory. [9.1](09-explanations/01-reasons-from-the-model.md)

**SME (small and medium-sized enterprise)**: a small business; in this project, a UK private limited
company. [1.1](01-the-idea/01-a-suppliers-worry.md)

**src layout**: keeping the code inside a `src/` folder so tests use it exactly as an installed
package. [2.1](02-setting-up-the-workshop/01-a-home-for-the-project.md)

**SS1/23**: the UK Prudential Regulation Authority's principles for how banks manage model risk.
[9.1](09-explanations/01-reasons-from-the-model.md)

**Stratified sample**: a sample that picks different groups at different rates.
[4.3](04-labels-and-time/03-sampling-and-weights.md)

**Structured log**: the program's diary, written as named fields rather than sentences so it can be
searched. [2.3](02-setting-up-the-workshop/03-settings-secrets-and-logs.md)

**Survival analysis**: modelling the time until an event, including stories that haven't ended yet.
[7.1](07-when-not-only-if/01-two-ways-to-leave.md)

**Terraform**: the most widely used tool for infrastructure as code.
[13.2](13-shipping-it/02-the-cloud-with-terraform.md)

**Test**: a small program that checks a piece of code does what it should.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Top-10% capture**: the share of next year's failures found among the 10% of companies ranked
riskiest. [6.2](06-the-models/02-judging-fairly.md)

**Trade credit**: a supplier delivering now and being paid later; in effect, a short loan to the
customer. [1.1](01-the-idea/01-a-suppliers-worry.md)

**Training/serving skew**: the live system computing a fact differently from how the model learned it.
[10.1](10-serving/01-scoring-any-company-live.md)

**TreeSHAP**: a fast, exact way to compute SHAP values for tree models, built into LightGBM.
[9.1](09-explanations/01-reasons-from-the-model.md)

**Trivy**: a free tool that scans container images for known security holes.
[13.2](13-shipping-it/02-the-cloud-with-terraform.md)

**Tuning**: choosing a model's settings that aren't learned from the data, such as how many trees.
[6.1](06-the-models/01-the-model-ladder.md)

**Type hint**: a short label in the code saying what kind of value goes where.
[2.4](02-setting-up-the-workshop/04-safety-nets.md)

**Unsecured creditor**: someone owed money with no asset pledged to them; usually last in the queue.
[1.1](01-the-idea/01-a-suppliers-worry.md)

**uv**: one fast tool that installs Python, creates virtual environments, installs libraries and locks
versions. [2.2](02-setting-up-the-workshop/02-python-uv-and-the-lock-file.md)

**Validation report**: a structured review of a model's design, data, performance and defects.
[14.2](14-the-finish-line/02-the-paperwork-a-bank-expects.md)

**Virtual environment**: a private copy of Python and its libraries for one project, kept in `.venv/`.
[2.2](02-setting-up-the-workshop/02-python-uv-and-the-lock-file.md)

**Watchlist**: a list of customers, each with an exposure, rescored every week.
[10.2](10-serving/02-the-api-and-watchlists.md)

**Winding-up petition**: a creditor asking a court to close a company; a warning sign, never the label.
[4.1](04-labels-and-time/01-what-counts-as-failure.md)
