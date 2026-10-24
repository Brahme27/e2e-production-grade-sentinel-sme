# syntax=docker/dockerfile:1.7
# Two images from one file:
#   api     FastAPI scoring service: runtime + "serve" + "llm" groups (no training libraries)
#   worker  Prefect scheduler, batch scoring, monitoring: adds "ml" and "ops"
# Data, the model bundle and reports are mounted (they are produced by the pipeline, not
# baked in), so retraining never requires rebuilding an image.

FROM python:3.12-slim AS base-builder
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./

FROM base-builder AS api-builder
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --group serve --group llm --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --group serve --group llm --no-editable

FROM base-builder AS worker-builder
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --group ml --group llm --group ops --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --group ml --group llm --group ops --no-editable

FROM python:3.12-slim AS runtime-base
# libgomp: OpenMP runtime LightGBM needs at prediction time
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 app
WORKDIR /app
COPY configs ./configs
COPY cache ./cache
ENV PYTHONUNBUFFERED=1 SENTINEL_ENV=prod SENTINEL_LOG_JSON=true \
    SENTINEL_CONFIGS_DIR=/app/configs SENTINEL_LLM_CONFIG_PATH=/app/configs/litellm.yaml \
    SENTINEL_LLM_CACHE_DIR=/app/cache/llm SENTINEL_DATA_DIR=/data SENTINEL_ARTIFACTS_DIR=/artifacts \
    SENTINEL_REPORTS_DIR=/reports OMP_NUM_THREADS=1 POLARS_MAX_THREADS=2

FROM runtime-base AS api
COPY --from=api-builder /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=40s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["uvicorn", "sentinel.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime-base AS worker
COPY --from=worker-builder /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH PREFECT_HOME=/tmp/prefect
USER 10001
CMD ["python", "-m", "sentinel.flows", "serve"]
