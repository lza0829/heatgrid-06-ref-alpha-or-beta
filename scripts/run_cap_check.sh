#!/usr/bin/env bash
set -euo pipefail
# 帽内比对入口。单基准场次：照旧使用 $FIX/reference.csv，规矩不变。
# 双基准场次（含 baselines.txt 名册或 reference_alpha/beta.csv）：
# 按持久化听边（data/runs/listen_side.txt，甲=alpha/乙=beta）只取所听那份
# 基准比对，并打印 LISTEN_SIDE / BASELINE_IDENTITY，保证所有入口听边贯通。
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FIX="${1:-$ROOT/data/fixtures}"
OUT="${2:-$ROOT/data/runs/cap_out.csv}"
BIN="$ROOT/build/normal/heat_solve"
CAP="$(tr -d '[:space:]' < "$FIX/err_cap.txt")"
REF="$FIX/reference.csv"

if [[ -f "$FIX/baselines.txt" ]] || { [[ -f "$FIX/reference_alpha.csv" && -f "$FIX/reference_beta.csv" ]]; }; then
  RESOLVED="$(python3 -I "$ROOT/harness/dual_ref.py" resolve "$FIX")"
  SIDE="$(printf '%s' "$RESOLVED" | awk '{print $1}')"
  REF_NAME="$(printf '%s' "$RESOLVED" | awk '{print $2}')"
  REF="$FIX/$REF_NAME"
  echo "LISTEN_SIDE=$SIDE"
  echo "BASELINE_IDENTITY=$REF_NAME"
fi

mkdir -p "$(dirname "$OUT")"
"$BIN" "$FIX/grid_spec.txt" "$FIX/boundary.txt" "$FIX/sources.txt" \
  "$REF" "$OUT" "$CAP"
