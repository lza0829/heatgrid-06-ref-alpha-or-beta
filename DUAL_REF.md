# 双基准听边裁定（甲=alpha / 乙=beta）

同一场次挂载两份彼此对不齐的基准剖面时，帽内校核与通关并表只跟**当前持久化听边**
所指的那一份基准裁定过/灭；另一份基准只作对照叙述，**不得单独改灯**。只挂一份
`reference.csv` 的场次（根主场次、`slot_a_baseline`、`slot_b_neighbor` 及其他
单基准夹具）比对规矩照旧，本机制不介入。

## 听边状态（持久化、冷启不变）

- 状态文件：`data/runs/listen_side.txt`，内容仅 `alpha`（甲，默认）或 `beta`（乙）。
- 每次裁定都新读该文件；换面用原子替换（临时文件 + `os.replace`）。
- 新进程 / 冷启后读到同一文件即认同一基准身份；环境变量 `HEATGRID_LISTEN_SIDE`
  仅作单次覆盖，不是持久身份。
- 别名：`alpha/a/jia/甲/1` ↔ 甲；`beta/b/yi/乙/2` ↔ 乙（大小写不敏感）。

```bash
bash scripts/listen_side.sh status     # 读当前听边（等价 python3 -I harness/dual_ref.py side）
bash scripts/listen_side.sh alpha      # 听甲：两对双基准权威灯均“过”
bash scripts/listen_side.sh beta       # 听乙：两对双基准权威灯均“灭”，灯色对调
bash scripts/run_dual_ref.sh           # 生成完整核验报告（不换面）
```

## 双基准夹具（两对，偏差落在不同格子）

| 场次 | 甲份 `reference_alpha.csv` | 乙份 `reference_beta.csv` | 甲/乙对不齐格（列,行） | 误差帽 | 听甲 | 听乙 |
|---|---|---|---|---|---|---|
| `data/fixtures/ref_pair_1/` | 与求解截面一致（残差 ~5e-11） | 甲份在 **(5,5)** 叠加 +0.0200 | `(5, 5)` | 0.001 | 过 PASS | 灭 FAIL |
| `data/fixtures/ref_pair_2/` | 与求解截面一致（残差 ~5e-11） | 甲份在 **(11,10)** 叠加 +0.0200 | `(11, 10)` | 0.001 | 过 PASS | 灭 FAIL |

- 两份乙基准的决定性偏差在**不同格子**，但由**同一条全局听边**贯通裁定：
  听甲时两场都过、听乙时两场都灭，不存在“一笔听甲、一笔听乙”。
- 每份双基准夹具的 `baselines.txt` 是身份名册：`<side> <file.csv> <说明>`；
  即使没有名册，`harness/dual_ref.py` 也按 `reference_alpha/beta.csv` 约定发现。
- 乙份偏差 0.02 ≫ 帽 0.001，且只落在一个格子：听乙时最大偏差即叠加格、
  超帽格数 1，灯灭结论由该份基准的偏差叙述单独支撑，余量充足、无临界抖动。
- 极性为“**听甲则过、听乙则灭**”；换面后两对权威灯整体对调（已用
  `data/runs/dual/dual_ref_report_alpha.json` 与 `_beta.json` 快照断言）。

## 对外交出的两份可核结果

1. **场次装载上的基准身份** —— `GET /api/grid`（`catalog_view`）与
   `python3 -I harness/dual_ref.py identity`：逐场列出甲/乙文件名、
   完整 sha256（行内展示前 12/16 位）、字节数、当前听边与状态文件路径；
   页面“场次装载”同步展示。
2. **相对所听基准的偏差叙述 + 灯矩阵** —— `GET /api/listen`
   （`dual_ref_view`）与报告文件：
   - `data/runs/dual/dual_ref_report.txt` / `.json`（每次运行重写）；
   - 叙述含：基准身份（含 sha）、相对**所听那份**基准的最大绝对偏差、误差帽、
     最大偏差格、超帽格数、帽内裁定（过/灭），以及“未听的另一份裁定为 X、
     但不得单独改灯”的对照句；
   - 矩阵含每场的听甲灯、听乙灯、当前权威灯、甲/乙偏差格、两基准对不齐格。

**并表一致性**：`POST /api/suite`（“通关并表”）的 7 行检查含
`双基准听边`，其 `ok` 取当前听边下两场权威灯的合取；`lines` 末尾的
`听边身份 · 甲(alpha)：ref_pair_1听甲灯过、ref_pair_2听甲灯过` 与
帽内校核页（`GET /api/error` 追加的双基准叙述）、`GET /api/listen`
是同一份持久化听边、同一份裁定。默认交付状态为 alpha，`/api/suite` 七项全过。

换面的 HTTP 入口：

```bash
curl -s http://127.0.0.1:14900/api/listen                 # 现状（不换面）
curl -s -X POST http://127.0.0.1:14900/api/listen \
  -H 'Content-Type: application/json' -d '{"side":"beta"}'
curl -s -X POST http://127.0.0.1:14900/api/suite          # 并表灯色随听边一致
curl -s -X POST http://127.0.0.1:14900/api/listen \
  -H 'Content-Type: application/json' -d '{"side":"alpha"}'  # 恢复默认绿灯
```

前端在顶栏新增 **“双基准听边”** 页（`/dual`，`frontend/src/App.jsx`）：
甲/乙换面按钮直接打 `POST /api/listen`，展示身份卡（文件名 + sha 前缀 +
权威灯）、四条偏差叙述与八列灯矩阵。

## 入口贯通

- `scripts/run_cap_check.sh <fixture> <out.csv>`：检测到双基准名册/双文件时，
  先 `dual_ref.py resolve` 按持久化听边解析出**那一份**基准并打印
  `LISTEN_SIDE=` / `BASELINE_IDENTITY=`，再跑同一个求解器；单基准目录
  （含根主场次与邻签双槽）走原路径 `$FIX/reference.csv`，输出不含 LISTEN_SIDE。
- `scripts/run_dual_slot.sh` → `harness/dual_slot.py`：只跑
  `slot_a_baseline` / `slot_b_neighbor` 的单基准 `reference.csv`，产出
  `data/runs/slot_a.csv`、`slot_b.csv`；双基准模块不会发现或改写这两个槽。
- 双基准的截面中间表只写 `data/runs/dual/sections/<fixture>__<side>.csv`，
  报告只写 `data/runs/dual/`，不碰任何夹具基准与邻签产物。
- 访存巡检：`bash scripts/run_asan.sh` 跑 ASan 构建的根主场次，成功打印
  `ASAN_CLEAN=1`。脚本对“ASan 运行时启动期随机崩溃/信号风暴（无真实报告）”
  做有限重试（`ASAN_ATTEMPTS`、`ASAN_ATTEMPT_TIMEOUT` 可调）；真实
  sanitizer 报告立即判 `ASAN_CLEAN=0`，不重试掩盖。Docker 镜像内由
  `Dockerfile.api` 用发行版工具链全新构建，无此本地重定位运行时抖动。

## 新增/改动文件

- 新增 `harness/dual_ref.py`（标准库，裁定/身份/报告/CLI/视图）
- 新增 `scripts/listen_side.sh`、`scripts/run_dual_ref.sh`、`scripts/wire_dual_refs.py`
- 新增夹具：`data/fixtures/ref_pair_1|2/{reference_alpha,reference_beta,baselines.txt}`、
  `data/fixtures/slot_a_baseline/reference.csv`、`data/fixtures/slot_b_neighbor/reference.csv`
- 新增持久状态 `data/runs/listen_side.txt` 与报告 `data/runs/dual/`（含 alpha/beta 快照）
- 改动 `harness/suite.py`、`backend/app/main.py`（`/api/listen`、透传双基准块）、
  `frontend/src/App.jsx`、`frontend/src/styles.css`（听边页）
- 改动求解器指标输出 `solver/include/heatgrid/types.hpp`、
  `solver/src/error_metric.cpp`、`solver/src/main_solve.cpp`
  （新增 `ARGMAX_I/J`、`OVER_CELLS`，供偏差叙述定位）
- 加固 `scripts/run_cap_check.sh`（双基准听边解析）、`scripts/run_asan.sh`、
  `scripts/run_solve.sh`、`scripts/run_asan_matrix.sh`（限时/进程直达/签名识别）
