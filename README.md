# 热格（heatgrid）

二维热传导有限差分求解器观测底座。端口：观测页 `9900`，控制面 `14900`。

```bash
docker compose down -v
docker compose up -d --build
```

打开 http://127.0.0.1:9900

## 双基准听边（甲=alpha / 乙=beta）

`ref_pair_1`、`ref_pair_2` 各挂载甲/乙两份对不齐的基准，决定性偏差分别落在
`(5,5)` 与 `(11,10)`。帽内校核与通关并表只跟持久化听边
`data/runs/listen_side.txt` 所指基准裁定：默认听甲（两场过）；切到听乙则两场
权威灯对调为灭，冷启新进程仍认同一身份。详见 [DUAL_REF.md](DUAL_REF.md)。

```bash
bash scripts/listen_side.sh status     # alpha | beta
bash scripts/listen_side.sh beta       # 换面并复跑矩阵
bash scripts/run_dual_ref.sh           # 两份可核结果：身份 sha256 + 偏差叙述/灯矩阵
bash scripts/run_dual_slot.sh          # 邻签单基准双槽，照旧规矩
bash scripts/run_asan.sh               # 访存巡检 ASAN_CLEAN=1
```

控制面新增 `GET/POST /api/listen`（`{"side":"alpha"|"beta"}`），
`POST /api/suite` 的“双基准听边”行与帽内叙述同边同灯；前端顶栏“双基准听边”
页可直接换面。
