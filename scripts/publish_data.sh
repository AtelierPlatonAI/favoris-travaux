#!/usr/bin/env bash
# One-off, run locally: creates the "data" release and uploads the heavy files the workflows download.
set -euo pipefail
cd "$(dirname "$0")/.."
DATA="${FAVORIS_DATA:-data}"
gh release view data >/dev/null 2>&1 || gh release create data --title "Data" --notes "Files used by the nightly and weekly workflows. Not a software release."
gh release upload data "$DATA/works.parquet" "$DATA/titles.parquet" "$DATA/title_emb.npy" \
  "$DATA/names.json" "$DATA/predictions.parquet" "$DATA/buyers.parquet" --clobber
