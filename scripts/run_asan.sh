#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/build/asan/heat_solve"
OUT="$ROOT/data/runs/out_asan.csv"
LOG="$ROOT/data/runs/asan.log"
mkdir -p "$ROOT/data/runs"

# 访存巡检：以 ASan 构建跑根基准场次。
# 说明：在个别受限内核/用户态重定位工具链组合下，ASan 运行时可能在进程
# 启动早期随机崩溃或陷入 DEADLYSIGNAL 信号风暴（日志只有裸 banner、
# 没有任何 AddressSanitizer 报告，且同一份二进制多次启动结果不一）——
# 这是运行环境的启动期抖动，不是求解器的内存缺陷。因此这里对“无报告、
# 未产出 OK= 裁定”的运行做有限重试；但凡出现真实 sanitizer 报告
# （ERROR: AddressSanitizer / heap-/stack-/global-buffer-overflow /
# use-after-free / LeakSanitizer 等）立即判不干净，绝不重试掩盖。
ASAN_ATTEMPTS="${ASAN_ATTEMPTS:-3}"
ASAN_ATTEMPT_TIMEOUT="${ASAN_ATTEMPT_TIMEOUT:-45}"

REAL_DIRTY_RE='ERROR: AddressSanitizer|heap-buffer-overflow|stack-buffer-overflow|global-buffer-overflow|use-after-free|use-after-scope|LeakSanitizer|double-free|attempting free|heap-use-after'

code=1
for ((attempt = 1; attempt <= ASAN_ATTEMPTS; attempt++)); do
  : > "$LOG"
  set +e
  ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 \
    timeout -k 5 "$ASAN_ATTEMPT_TIMEOUT" "$ROOT/scripts/run_solve.sh" "$BIN" "$OUT" >"$LOG" 2>&1
  code=$?
  set -e

  if grep -Eiq "$REAL_DIRTY_RE" "$LOG"; then
    echo "ASAN_CLEAN=0"
    echo "ASAN_REAL_REPORT=1 attempt=$attempt"
    exit 1
  fi

  # 求解器正常跑完会打印 OK=0/1，且退出码只可能是 0（帽内）/1（超帽）。
  if grep -q '^OK=' "$LOG" && { [[ $code -eq 0 || $code -eq 1 ]]; }; then
    echo "ASAN_CLEAN=1"
    if [[ $attempt -gt 1 ]]; then
      echo "ASAN_RETRY_RECOVERED=1 attempts=$attempt"
    fi
    exit 0
  fi

  echo "ASAN_TRANSIENT_LAUNCH_FAILURE=1 attempt=$attempt rc=$code log_lines=$(wc -l < "$LOG")"
done

echo "ASAN_CLEAN=0"
echo "ASAN_RUNTIME_UNSTABLE=1 attempts=$ASAN_ATTEMPTS rc=$code"
exit 1
