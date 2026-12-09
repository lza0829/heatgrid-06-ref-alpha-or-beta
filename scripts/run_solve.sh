#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${1:-$ROOT/build/normal/heat_solve}"
OUT="${2:-$ROOT/data/runs/out.csv}"
mkdir -p "$(dirname "$OUT")"
ERR_CAP="$(tr -d '[:space:]' < "$ROOT/data/fixtures/err_cap.txt")"
# exec：让求解器进程直接替换本 shell，外部 timeout/进程组信号能直达求解器，
# 避免巡检超时后留下孤儿 heat_solve 空转。
exec "$BIN" \
  "$ROOT/data/fixtures/grid_spec.txt" \
  "$ROOT/data/fixtures/boundary.txt" \
  "$ROOT/data/fixtures/sources.txt" \
  "$ROOT/data/fixtures/reference.csv" \
  "$OUT" \
  "$ERR_CAP"
