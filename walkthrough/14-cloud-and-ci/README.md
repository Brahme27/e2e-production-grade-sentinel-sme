# Phase 14: Cloud and CI ("ready to deploy, without spending a penny yet")

**Folders:** `infra/terraform/`, `.github/workflows/ci.yml`

## The AWS design (London region)
```
Internet ─HTTPS─> ALB ─/──────> console (ECS Fargate, Next.js)
                     └─/v1/*──> API (ECS Fargate) ──> RDS Postgres (watchlists, runs)
                                     │
                       EFS /data ◄───┴──── worker task (same image family, one job per run)
          (serving.duckdb, model,          ▲
           reports, document cache)        └── EventBridge Scheduler:
                                               monthly ingest → serving refresh → monitoring,
                                               weekly portfolio rescoring
Secrets Manager (API key, Groq key, webhook URL, RDS password) · ECR · S3 lake archive
GitHub Actions → OIDC role (no long-lived AWS keys) · AWS Budget alert
```

| Choice | Why |
|---|---|
| ECS Fargate | containers without managing servers; the worker runs only while a job runs |
| EventBridge Scheduler + one worker image | each schedule passes a different command (`ingest`, `serving`, `batch`, `monitor`), so there is no always-on scheduler to pay for |
| EFS for `/data` | the worker writes the serving store and model; the API reads them; no copy step |
| RDS Postgres | watchlists and scoring history need a real database; its password is an RDS-managed secret, turned into a connection URL inside the app |
| GitHub OIDC | CI deploys with short-lived credentials; nothing secret is stored in GitHub |
| Budget alert | an email before a forgotten resource becomes a surprise |

**Analogy:** an architect's full drawings, approved by the building inspector
(`terraform validate`), with no ground broken yet.

## Not applied, on purpose
`terraform plan` shows what *would* be created. Applying costs money (NAT gateway, RDS, ALB:
roughly £40–70 a month if left on), so it is left to the owner. You would need an AWS
account, a domain name, and an ACM certificate.

## CI (GitHub Actions, on every push)
| Job | Checks |
|---|---|
| python | ruff lint + format, mypy --strict, pytest with an 80% coverage gate (offline, no API keys) |
| frontend | eslint + production build |
| infra | `terraform fmt` + `validate` |
| docker | builds the api, worker and console images, Trivy vulnerability scan, starts the API and checks `/health` (200) and `/ready` (503 without a model) |

The data pipeline is **not** run in CI: the Gazette's 10-second crawl delay makes a full
rebuild take a night. It runs on its own schedule instead.

## How to run
```bash
cd infra/terraform/envs/dev
terraform init -backend=false && terraform validate
cp terraform.tfvars.example terraform.tfvars   # fill in, then: terraform plan
```
