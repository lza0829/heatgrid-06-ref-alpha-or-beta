#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双基准夹具接线（一次性生成，可重复运行，确定性）。

为两对双基准场次 ref_pair_1 / ref_pair_2 各生成两份彼此对不齐的剖面：
- reference_alpha.csv（甲）：按夹具自身 grid/boundary/sources 以与
  solver/src/main_solve.cpp 完全相同的 FTCS 顺序算出的截面，误差为数值
  舍入级（远小于 err_cap=0.001），故“听甲则过”。
- reference_beta.csv（乙）：在甲份截面的指定格子上叠加 0.02 抬温
  （≫ 帽 0.001），故“听乙则灭”。两对的抬温格子不同：
  ref_pair_1 -> 列5/行5；ref_pair_2 -> 列11/行10。
并写 baselines.txt 身份册（甲/乙、文件名、说明）。

另给邻签槽 slot_a_baseline / slot_b_neighbor 补一份【单基准】
reference.csv（各自独立，不挂双名册），保持“单基准比对照旧”，且双基准
听边逻辑永不触碰这两个槽。

运行：python3 -I scripts/wire_dual_refs.py
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data" / "fixtures"

DELTA = 0.02
# (夹具, 乙份偏差格 (i=列, j=行), 说明)
DUAL_PAIRS = [
    ("ref_pair_1", (5, 5), "乙份在列5行5叠加+0.0200（与甲对不齐格）"),
    ("ref_pair_2", (11, 10), "乙份在列11行10叠加+0.0200（与甲对不齐格，区别于ref_pair_1）"),
]
SINGLE_SLOTS = ["slot_a_baseline", "slot_b_neighbor"]


def parse_grid(path: Path) -> dict:
    spec = {"nx": 16, "ny": 16, "dx": 1.0, "dy": 1.0, "alpha": 0.2, "dt": 0.1, "steps": 20}
    for line in path.read_text(encoding="utf-8").splitlines():
        p = line.split()
        if len(p) >= 2 and p[0] in spec:
            spec[p[0]] = float(p[1]) if p[0] not in ("nx", "ny", "steps") else int(p[1])
    return spec


def parse_boundary(path: Path) -> dict:
    bc = {
        "west": ("fixed", 1.0), "east": ("fixed", 0.0),
        "south": ("insulate", 0.0), "north": ("insulate", 0.0),
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        p = s.split()
        if len(p) >= 2 and p[0] in bc:
            val = float(p[2]) if len(p) >= 3 else 0.0
            bc[p[0]] = (p[1], val)
    return bc


def parse_sources(path: Path) -> list[tuple[int, int, float]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        p = s.split()
        if len(p) >= 3:
            try:
                out.append((int(p[0]), int(p[1]), float(p[2])))
            except ValueError:
                continue
    return out


def simulate(spec: dict, bc: dict, sources: list[tuple[int, int, float]]) -> list[list[float]]:
    """与 main_solve.cpp 同序：每步 FTCS 内点 -> 热源入 nxt -> 边界覆盖 -> 交换。"""
    nx, ny = spec["nx"], spec["ny"]
    rx = spec["alpha"] * spec["dt"] / (spec["dx"] ** 2)
    ry = spec["alpha"] * spec["dt"] / (spec["dy"] ** 2)
    cur = [[0.0 for _ in range(nx)] for _ in range(ny)]
    nxt = [row[:] for row in cur]

    def apply_bc(f: list[list[float]]) -> None:
        for j in range(ny):
            mode, val = bc["west"]
            f[j][0] = val if mode == "fixed" else f[j][1]
            mode, val = bc["east"]
            f[j][nx - 1] = val if mode == "fixed" else f[j][nx - 2]
        for i in range(nx):
            mode, val = bc["south"]
            f[0][i] = val if mode == "fixed" else f[1][i]
            mode, val = bc["north"]
            f[ny - 1][i] = val if mode == "fixed" else f[ny - 2][i]

    apply_bc(cur)
    for _ in range(spec["steps"]):
        for j in range(1, ny - 1):
            for i in range(1, nx - 1):
                c = cur[j][i]
                lap = rx * (cur[j][i + 1] - 2.0 * c + cur[j][i - 1]) + ry * (
                    cur[j + 1][i] - 2.0 * c + cur[j - 1][i]
                )
                nxt[j][i] = c + lap
        for j in range(ny):  # 边格拷贝，随后 apply_bc 覆盖
            nxt[j][0] = cur[j][0]
            nxt[j][nx - 1] = cur[j][nx - 1]
        for i in range(nx):
            nxt[0][i] = cur[0][i]
            nxt[ny - 1][i] = cur[ny - 1][i]
        for i, j, power in sources:
            if 0 <= i < nx and 0 <= j < ny:
                nxt[j][i] += power * spec["dt"]
        apply_bc(nxt)
        cur, nxt = nxt, cur
    return cur


def write_csv(path: Path, field: list[list[float]]) -> None:
    path.write_text(
        "\n".join(",".join(f"{v:.10f}" for v in row) for row in field) + "\n",
        encoding="utf-8",
    )


def wire_dual(name: str, cell: tuple[int, int], note: str) -> None:
    d = FIX / name
    spec = parse_grid(d / "grid_spec.txt")
    bc = parse_boundary(d / "boundary.txt")
    sources = parse_sources(d / "sources.txt")
    base = simulate(spec, bc, sources)

    alpha_path = d / "reference_alpha.csv"
    beta_path = d / "reference_beta.csv"
    write_csv(alpha_path, base)

    beta = [row[:] for row in base]
    i, j = cell
    beta[j][i] += DELTA
    write_csv(beta_path, beta)

    manifest = (
        "# 双基准身份册：side  reference_file  身份说明\n"
        "# 听边由 data/runs/listen_side.txt 持久化裁定；只跟所听那份改灯。\n"
        f"alpha reference_alpha.csv 甲份基准（与求解截面一致，听甲应过；{note}）\n"
        f"beta  reference_beta.csv 乙份基准（{note}；听乙应灭）\n"
    )
    (d / "baselines.txt").write_text(manifest, encoding="utf-8")
    print(f"wired dual {name}: alpha={alpha_path.name} beta={beta_path.name} bump_cell=({i},{j})")


def wire_single(name: str) -> None:
    d = FIX / name
    spec = parse_grid(d / "grid_spec.txt")
    bc = parse_boundary(d / "boundary.txt")
    sources = parse_sources(d / "sources.txt")
    field = simulate(spec, bc, sources)
    write_csv(d / "reference.csv", field)
    print(f"wired single {name}: reference.csv ({spec['nx']}x{spec['ny']}, {len(sources)} sources)")


def main() -> None:
    for name, cell, note in DUAL_PAIRS:
        wire_dual(name, cell, note)
    for name in SINGLE_SLOTS:
        wire_single(name)
    print("WIRE_DONE")


if __name__ == "__main__":
    main()
