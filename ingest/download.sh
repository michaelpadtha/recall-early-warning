#!/usr/bin/env bash
# Download NHTSA flat files (about 400 MB) and convert them to typed parquet.
set -euo pipefail
D=data/nhtsa; mkdir -p $D/{cmpl,rcl,inv}; B=https://static.nhtsa.gov/odi/ffdd
curl -sSf -o $D/cmpl/c.zip $B/cmpl/FLAT_CMPL.zip
curl -sSf -o $D/rcl/r.zip  $B/rcl/FLAT_RCL_POST_2010.zip
curl -sSf -o $D/inv/i.zip  $B/inv/FLAT_INV.zip
for d in cmpl rcl inv; do (cd $D/$d && unzip -qo ./*.zip && rm ./*.zip); done
for t in c r i; do python ingest/stage_raw.py $D data/raw $t; done
