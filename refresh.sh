#!/usr/bin/env bash
# One command: latest NHTSA files -> parquet -> dbt models and tests -> new ranked watchlist. No AI calls.
set -euo pipefail
cd "$(dirname "$0")"; export DBT_SEND_ANONYMOUS_USAGE_STATS=false
bash ingest/download.sh
dbt build --profiles-dir . --select staging intermediate --exclude "test_type:data,int_recall_events"
python analysis/watchlist.py
dbt build --profiles-dir .
cp data/out/watchlist.csv "data/out/watchlist_$(date +%F).csv"
