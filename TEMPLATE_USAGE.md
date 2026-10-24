# Using this template

Extracted from **CrediSure** (project 02): the tooling and conventions every portfolio
project shares.

## Start a new project
```bash
cp -r ai-project-template my-new-project && cd my-new-project
# rename the package everywhere (folder + imports + env prefix):
mv src/sentinel src/<pkg>
grep -rl "sentinel\|SENTINEL\|Sentinel-SME" --exclude-dir=.venv . | xargs sed -i "s/sentinel/<pkg>/g; s/SENTINEL/<PKG>/g; s/Sentinel-SME/<Name>/g"
git init -b main && uv sync && uv run pre-commit install && uv run poe check
```

## What you get
| Concern | Included |
|---|---|
| Python env | uv, Python 3.12, lockfile; dependency groups `runtime` / `llm` / `ml` / `dev` |
| Quality | ruff (strict rule set), mypy --strict, pytest + coverage ≥ 80%, hypothesis |
| Hooks | pre-commit: whitespace, YAML/TOML, large files, private keys, gitleaks, ruff, mypy |
| Config | pydantic-settings (`SENTINEL_` env prefix, `.env`), secrets as `SecretStr` |
| Logging | structlog: pretty locally, JSON in containers |
| API | FastAPI factory: `/health`, `/ready`, `/metrics`, API-key-protected `/v1` router |
| LLM | LiteLLM router with aliases (`reasoning-large`, `fast-small`) + fallbacks, free open-weight models |
| Docker | multi-stage, runtime-only deps, non-root numeric UID, health check, thread pinning |
| CI | lint → format → types → tests → docker build + health check |
| Walkthrough | `walkthrough/` with the chunk format and phase 01 already written |

## Walkthrough chunk format
Every chunk file answers: **What · Why · How it works (plain words + analogy) · Tech used
and why · How to run · What you should see.** Write the chunk right after building it, and
commit code + chunk together.

## Lessons carried over from CrediSure
- Keep training-only libraries out of runtime imports (add a guard test).
- One process per container; scale with replicas.
- Cache/replay LLM calls in tests; never hit real APIs in CI.
- Every README number must come from a script in the repo.
