#!/usr/bin/env bash
# Rebuild everything downstream of the Gazette harvest, in order, stopping at the first
# failure. Run from the project root after `python -m sentinel.ingest.gazette` completes:
#   bash scripts/final_run.sh
set -euo pipefail
export POLARS_MAX_THREADS=4
log() { echo "$(date -u +%FT%TZ) $*"; }

test -f data/bronze/gazette/notices.parquet || { log "no Gazette notices yet"; exit 1; }
rm -f data/silver/gazette/notices_resolved.parquet   # re-resolve against the new notices

for stage in population sample financials gold; do
  extra=""
  [ "$stage" = population ] && extra="--force"
  log "dataset $stage"
  uv run python -m sentinel.dataset "$stage" $extra
done
log "train";   uv run python -W ignore -m sentinel.models.train
log "serving"; uv run python -m sentinel.serving.store
log "monitor"; uv run python -m sentinel.flows monitor
log "results"; uv run python -m sentinel.results
log "done"
