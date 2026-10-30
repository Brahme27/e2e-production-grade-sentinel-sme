[Sentinel-SME guide](../README.md) › Part 13: Shipping it

# 13.2 The cloud with Terraform, and CI

In [the last chapter](01-the-whole-stack-in-containers.md) we ran the whole stack on one laptop. A
real credit team would run it in the cloud, where it stays up when the laptop closes. This chapter
designs that setup on **AWS** (Amazon Web Services), writes it down as code, and checks it, without
spending a penny.

## Infrastructure written as code

You can build cloud resources by clicking through AWS's website. It works once, but nobody can review
it, repeat it, or say exactly what was clicked six months later. **Infrastructure as code** describes
every resource in text files instead, kept in Git like any other code. **Terraform** is the most
widely used tool for this. You write what you want; `terraform plan` shows what *would* be created,
and `terraform apply` creates it. AWS's own tool, CloudFormation, does a similar job but only for
AWS, while Terraform works with almost any cloud. Think of an architect's full drawings, approved by
the building inspector, before any ground is broken.

## The design, in London

```
Internet ─HTTPS─► load balancer ─/──────► console (ECS Fargate)
                                 └─/v1/─► API (ECS Fargate) ──► RDS Postgres
                                              │
                  shared drive (EFS) ◄────────┴──── worker task, one job per run
                  serving store, model, reports          ▲
                                              EventBridge Scheduler (monthly and Monday jobs)
```

Each piece has a plain job:

- **Load balancer (ALB):** the front desk that sends each request to the right service, over HTTPS.
- **ECS Fargate:** runs our containers without us managing any servers. The worker runs only while a
  job runs, so it costs nothing in between.
- **RDS Postgres:** a managed database for watchlists and scores, with automatic backups. Its password
  is a secret that AWS creates and rotates; the app turns it into a connection address at start-up.
- **EFS:** a shared network drive. The worker writes the serving store and model; the API reads them.
- **EventBridge Scheduler:** the cloud alarm clock that starts the worker for each scheduled job.
- **Secrets Manager** for the keys, **ECR** to store our images, and **S3** for archive copies.
- **GitHub OIDC:** lets CI prove who it is to AWS with short-lived credentials, so no long-lived AWS
  password is ever stored in GitHub.
- **A budget alert:** an email before a forgotten resource becomes a surprising bill.

## Written, checked, never switched on

The Terraform files are complete and **validated**, but on purpose they have never been applied.
Running this design costs money (roughly £40 to £70 a month if left on, mostly the network gateway,
the database and the load balancer), and it needs an AWS account, a domain name and a security
certificate. So the decision to switch it on is left to whoever owns the account. A portfolio project
can show it knows how to deploy without paying to prove it.

## CI grows up

Back in Chapter 2.4, CI had one job. It now has four, and all of them run on every change:

| Job | What it checks |
|---|---|
| python | lint, format, strict type checks, and the tests with the 80% coverage gate, offline with no keys |
| frontend | the console's linter and a full production build |
| infra | Terraform's format check and `validate`, never `apply` |
| docker | builds the api, worker and console images, scans the API image, starts it, and checks it is alive but correctly *not ready* without a model |

The scan uses **Trivy**, a free tool that compares everything inside an image against public lists
of known security holes and reports the serious ones. That last check in the docker job is a nice
touch: with no model present, the API must say "alive" on `/health` and "not ready" on `/ready`. CI
proves the readiness logic works before any real data is involved.

One thing CI deliberately doesn't do is rebuild the data. The Gazette's ten-second politeness rule
makes that a night's work, so it runs on its own schedule, locally with Prefect or, in the AWS
design, from EventBridge.

*Want the details? See `walkthrough/14-cloud-and-ci/README.md`, `infra/terraform/` and
`.github/workflows/ci.yml`.*

So far: the cloud setup is designed, written as code and checked on every change, and CI guards the
code, the console, the infrastructure and the images. In Part 14 we step back and ask what we
achieved, and how honest we've been about it.

**Next →** [14.1 Results and honest limits](../14-the-finish-line/01-results-and-honest-limits.md)
