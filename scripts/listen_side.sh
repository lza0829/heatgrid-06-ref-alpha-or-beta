#!/usr/bin/env bash
set -euo pipefail
# 双基准听边换面：listen_side.sh [alpha|beta|status]
# 甲=alpha（默认），乙=beta。选择持久化到 data/runs/listen_side.txt，
# 冷启新进程仍读同一身份；换面后两对双基准的帽内灯与并表灯色对调。
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3}"
ACTION="${1:-status}"
case "$ACTION" in
  alpha|甲|a|A|jia|1)
    "$PY" -I "$ROOT/harness/dual_ref.py" set-side alpha
    ;;
  beta|乙|b|B|yi|2)
    "$PY" -I "$ROOT/harness/dual_ref.py" set-side beta
    ;;
  status|read|"")
    "$PY" -I "$ROOT/harness/dual_ref.py" side
    ;;
  report|check|run)
    exec "$PY" -I "$ROOT/harness/dual_ref.py" report
    ;;
  *)
    echo "usage: listen_side.sh [alpha|beta|status|report]" >&2
    exit 2
    ;;
esac
