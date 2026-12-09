#!/usr/bin/env bash
set -euo pipefail
# 双基准核验入口：跑两对双基准（ref_pair_1/ref_pair_2）× 甲乙两份基准，
# 产出两份可核结果：
#   1) data/runs/dual/dual_ref_report.json  —— 基准身份(sha256)+结构化偏差叙述+灯矩阵
#   2) data/runs/dual/dual_ref_report.txt   —— 人读叙述（身份与偏差可单独解释帽内过灭）
# 用法：run_dual_ref.sh [alpha|beta]   （可选先换面再核验；缺省按持久化听边）
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3}"
if [[ $# -ge 1 ]]; then
  "$PY" -I "$ROOT/harness/dual_ref.py" set-side "$1"
else
  "$PY" -I "$ROOT/harness/dual_ref.py" report
fi
