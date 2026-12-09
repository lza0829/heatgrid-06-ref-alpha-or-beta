# -*- coding: utf-8 -*-
"""双基准听边裁定：同一场次挂甲(alpha)/乙(beta)两份对不齐的基准剖面。

裁定规矩（题面唯一口径）：
- 单基准场次（夹具目录只有 reference.csv）比对规矩照旧，本模块不介入。
- 双基准场次（baselines.txt 名册，或同时存在 reference_alpha/beta.csv）
  的帽内灯与通关并表只跟“所听边”那份基准裁定；另一份基准的裁定只作
  对照叙述，绝不能单独改灯。
- 听边是持久化身份：data/runs/listen_side.txt 记 alpha(甲)/beta(乙)，
  换面写同一状态文件；冷启新进程读同一文件，仍认同一基准身份。

本模块只依赖 Python 标准库，既可被 harness.suite / FastAPI 导入，也可
直接 ``python3 -I harness/dual_ref.py report|side|set-side|resolve`` 运行。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("HEATGRID_ROOT") or Path(__file__).resolve().parents[1])
FIX = ROOT / "data" / "fixtures"
RUNS = ROOT / "data" / "runs"
DUAL_RUN = RUNS / "dual"
SECTION_DIR = DUAL_RUN / "sections"
STATE_FILE = RUNS / "listen_side.txt"
REPORT_JSON = DUAL_RUN / "dual_ref_report.json"
REPORT_TXT = DUAL_RUN / "dual_ref_report.txt"

# 甲=alpha，乙=beta。策略桩 harness/policies/ref_alpha|ref_beta 同此身份。
SIDE_CN = {"alpha": "甲", "beta": "乙"}
_ALIASES = {
    "alpha": "alpha", "a": "alpha", "jia": "alpha", "甲": "alpha", "1": "alpha",
    "beta": "beta", "b": "beta", "yi": "beta", "乙": "beta", "2": "beta",
}
# 名册缺省文件名约定（按优先级）
SIDE_FILE_CANDIDATES: dict[str, list[str]] = {
    "alpha": ["reference_alpha.csv", "ref_alpha.csv", "reference_a.csv", "reference_jia.csv"],
    "beta": ["reference_beta.csv", "ref_beta.csv", "reference_b.csv", "reference_yi.csv"],
}


def normalize_side(token: str | None) -> str | None:
    if token is None:
        return None
    t = str(token).strip().lower()
    if not t:
        return None
    return _ALIASES.get(t) or _ALIASES.get(str(token).strip())


# ---------------------------------------------------------------- 听边状态

def read_listen_side() -> str:
    """读取持久化听边；环境变量仅作单次覆盖，状态文件是冷启身份的唯一凭据。"""
    env_side = normalize_side(os.environ.get("HEATGRID_LISTEN_SIDE"))
    if env_side:
        return env_side
    for path in (STATE_FILE, FIX / "listen_side.txt", ROOT / "listen_side.txt"):
        try:
            raw = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        side = normalize_side(raw)
        if side:
            return side
    return "alpha"


def write_listen_side(side: str) -> Path:
    side = normalize_side(side) or "alpha"
    RUNS.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    tmp.write_text(f"{side}\n", encoding="utf-8")
    os.replace(tmp, STATE_FILE)
    return STATE_FILE


# ---------------------------------------------------------------- 基准名册

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _identity(side: str, ref_path: Path, label: str = "") -> dict[str, Any]:
    return {
        "side": side,
        "cn": SIDE_CN[side],
        "file": ref_path.name,
        "path": str(ref_path),
        "sha256": _sha256(ref_path),
        "bytes": ref_path.stat().st_size,
        "label": label or f"{SIDE_CN[side]}份基准",
    }


def parse_manifest(fdir: Path) -> dict[str, dict[str, Any]] | None:
    """解析 baselines.txt。

    行格式：``<side> <reference.csv> [身份说明…]``，side 可取 alpha/beta/甲/乙。
    """
    mf = fdir / "baselines.txt"
    if not mf.is_file():
        return None
    out: dict[str, dict[str, Any]] = {}
    for raw in mf.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        side = normalize_side(parts[0])
        if not side:
            continue
        ref_name = next((tok for tok in parts[1:] if tok.endswith(".csv")), None)
        if ref_name is None:
            ref_name = next((c for c in SIDE_FILE_CANDIDATES[side] if (fdir / c).is_file()), None)
        if not ref_name:
            continue
        ref_path = fdir / ref_name
        if not ref_path.is_file():
            continue
        try:
            name_idx = parts.index(ref_name)
            label = " ".join(parts[name_idx + 1:]).strip()
        except ValueError:
            label = ""
        out[side] = _identity(side, ref_path, label)
    return out or None


def load_baselines(fdir: Path) -> dict[str, dict[str, Any]]:
    """返回 {alpha: 身份, beta: 身份}；优先名册，缺省走文件名约定。"""
    manifest = parse_manifest(fdir)
    if manifest and "alpha" in manifest and "beta" in manifest:
        return manifest
    out: dict[str, dict[str, Any]] = dict(manifest or {})
    for side in ("alpha", "beta"):
        if side in out:
            continue
        for cand in SIDE_FILE_CANDIDATES[side]:
            p = fdir / cand
            if p.is_file():
                out[side] = _identity(side, p)
                break
    return out


def discover_dual_fixtures() -> list[Path]:
    found: list[Path] = []
    if not FIX.is_dir():
        return found
    for d in sorted(p for p in FIX.iterdir() if p.is_dir()):
        bl = load_baselines(d)
        if "alpha" in bl and "beta" in bl:
            found.append(d)
    return found


def identity_summary() -> dict[str, Any]:
    """场次装载页用：只读数册与状态，不跑求解器。"""
    side = read_listen_side()
    items: list[dict[str, Any]] = []
    lines: list[str] = []
    for fdir in discover_dual_fixtures():
        bl = load_baselines(fdir)
        a, b = bl["alpha"], bl["beta"]
        items.append({"fixture": fdir.name, "baselines": {"alpha": a, "beta": b}})
        lines.append(
            f"双基准场次 {fdir.name} 装载两份剖面：甲={a['file']}（sha256:{a['sha256'][:12]}）"
            f"｜乙={b['file']}（sha256:{b['sha256'][:12]}）"
        )
    lines.append(
        f"当前听边＝{SIDE_CN[side]}份基准（{side}）：并表与帽内只跟{SIDE_CN[side]}裁定，"
        f"另一份基准不得单独改灯；选择持久化于 {STATE_FILE.relative_to(ROOT)}"
    )
    return {"listen_side": side, "listen_cn": SIDE_CN[side], "state_file": str(STATE_FILE),
            "fixtures": items, "lines": lines}


# ---------------------------------------------------------------- 数值比对

def _read_kv(stdout: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    for ln in stdout.splitlines():
        if "=" in ln and not ln.startswith("LINE="):
            k, v = ln.split("=", 1)
            kv[k.strip()] = v.strip()
    return kv


def read_field_csv(path: Path, nx: int, ny: int) -> list[list[float]]:
    grid = [[0.0 for _ in range(nx)] for _ in range(ny)]
    if not path.is_file():
        return grid
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        j = 0
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or j >= ny:
                continue
            vals = line.split(",")
            for i, tok in enumerate(vals[:nx]):
                try:
                    grid[j][i] = float(tok)
                except ValueError:
                    pass
            j += 1
    return grid


def read_grid_size(fdir: Path) -> tuple[int, int]:
    nx, ny = 16, 16
    spec = fdir / "grid_spec.txt"
    if spec.is_file():
        for line in spec.read_text(encoding="utf-8", errors="replace").splitlines():
            p = line.split()
            if len(p) >= 2 and p[0] in ("nx", "ny"):
                try:
                    if p[0] == "nx":
                        nx = int(p[1])
                    else:
                        ny = int(p[1])
                except ValueError:
                    pass
    return nx, ny


def read_err_cap(fdir: Path) -> float:
    raw = (fdir / "err_cap.txt").read_text(encoding="utf-8", errors="replace").strip() if (fdir / "err_cap.txt").is_file() else "0.001"
    try:
        return float(raw.replace("\r", ""))
    except ValueError:
        return 0.001


def csv_deviation(section_csv: Path, ref_csv: Path, nx: int, ny: int, cap: float) -> dict[str, Any]:
    """从截面表与基准表独立复核偏差，给出最大偏差格与全部超帽格。"""
    got = read_field_csv(section_csv, nx, ny)
    ref = read_field_csv(ref_csv, nx, ny)
    max_err = 0.0
    cell = (0, 0)
    over: list[list[Any]] = []
    for j in range(ny):
        for i in range(nx):
            d = abs(got[j][i] - ref[j][i])
            if d > max_err:
                max_err = d
                cell = (i, j)
            if d > cap:
                over.append([i, j, d])
    return {"max_abs_err": max_err, "argmax_i": cell[0], "argmax_j": cell[1],
            "over_cells": len(over), "over_list": over[:12]}


def reference_divergence(a: dict[str, Any], b: dict[str, Any], nx: int, ny: int, cap: float) -> dict[str, Any]:
    ga = read_field_csv(Path(a["path"]), nx, ny)
    gb = read_field_csv(Path(b["path"]), nx, ny)
    max_diff = 0.0
    cell = (0, 0)
    over = 0
    for j in range(ny):
        for i in range(nx):
            d = abs(ga[j][i] - gb[j][i])
            if d > max_diff:
                max_diff = d
                cell = (i, j)
            if d > cap:
                over += 1
    return {"max_diff": max_diff, "cell_i": cell[0], "cell_j": cell[1], "over_cells": over}


# ---------------------------------------------------------------- 求解器运行

def solver_bin() -> Path:
    return ROOT / "build" / "normal" / "heat_solve"


def ensure_solver() -> Path:
    binp = solver_bin()
    if binp.is_file() and os.access(binp, os.X_OK):
        return binp
    script = ROOT / "scripts" / "build_solver.sh"
    if script.is_file():
        subprocess.run(["bash", str(script)], cwd=str(ROOT), capture_output=True, text=True, timeout=600)
    if binp.is_file():
        return binp
    raise RuntimeError(f"求解器未就绪：{binp}")


def run_against(fdir: Path, ident: dict[str, Any], cap: float, binp: Path, out_csv: Path) -> dict[str, Any]:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(binp),
        str(fdir / "grid_spec.txt"),
        str(fdir / "boundary.txt"),
        str(fdir / "sources.txt"),
        ident["path"],
        str(out_csv),
        f"{cap:.17g}",
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=180)
    kv = _read_kv(proc.stdout)
    parsed_ok = None
    if "OK" in kv:
        parsed_ok = kv["OK"] == "1"
    max_err = _safe_float(kv.get("MAX_ABS_ERR"))
    arg_i = _safe_int(kv.get("ARGMAX_I"))
    arg_j = _safe_int(kv.get("ARGMAX_J"))
    over = _safe_int(kv.get("OVER_CELLS"))
    return {
        "returncode": proc.returncode,
        "stdout_ok": parsed_ok,
        "max_abs_err": max_err,
        "argmax_i": arg_i,
        "argmax_j": arg_j,
        "over_cells": over,
        "summary": kv.get("SUMMARY", ""),
        "stderr_tail": "\n".join(proc.stderr.splitlines()[-4:]),
        "out_csv": str(out_csv),
    }


def _safe_float(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _safe_int(v: Any) -> int | None:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 裁定

def evaluate_fixture(fdir: Path, side: str | None = None, binp: Path | None = None) -> dict[str, Any]:
    side = normalize_side(side) or read_listen_side()
    baselines = load_baselines(fdir)
    if "alpha" not in baselines or "beta" not in baselines:
        raise ValueError(f"{fdir} 不是双基准场次")
    cap = read_err_cap(fdir)
    nx, ny = read_grid_size(fdir)
    binp = binp or ensure_solver()
    SECTION_DIR.mkdir(parents=True, exist_ok=True)

    sides: dict[str, Any] = {}
    for sd in ("alpha", "beta"):
        ident = baselines[sd]
        sec = SECTION_DIR / f"{fdir.name}__{sd}.csv"
        run = run_against(fdir, ident, cap, binp, sec)
        py = csv_deviation(sec, Path(ident["path"]), nx, ny, cap)
        max_err = run["max_abs_err"] if run["max_abs_err"] is not None else py["max_abs_err"]
        arg_i = run["argmax_i"] if run["argmax_i"] is not None else py["argmax_i"]
        arg_j = run["argmax_j"] if run["argmax_j"] is not None else py["argmax_j"]
        over = run["over_cells"] if run["over_cells"] is not None else py["over_cells"]
        lamp_pass = bool(run["stdout_ok"]) if run["stdout_ok"] is not None else (max_err <= cap)
        sides[sd] = {
            "cn": SIDE_CN[sd],
            "file": ident["file"],
            "sha256": ident["sha256"],
            "max_abs_err": max_err,
            "err_cap": cap,
            "argmax_i": arg_i,
            "argmax_j": arg_j,
            "over_cells": over,
            "over_list": py["over_list"],
            "ok": lamp_pass,
            "lamp": "PASS" if lamp_pass else "FAIL",
            "lamp_cn": "过" if lamp_pass else "灭",
            "solver_rc": run["returncode"],
        }

    auth = side if side in sides else "alpha"
    other = "beta" if auth == "alpha" else "alpha"
    auth_run = sides[auth]
    other_run = sides[other]
    div = reference_divergence(baselines["alpha"], baselines["beta"], nx, ny, cap)

    narrative = _narrative(fdir.name, baselines, auth, other, sides, div, cap)
    return {
        "fixture": fdir.name,
        "dir": str(fdir),
        "grid": {"nx": nx, "ny": ny},
        "err_cap": cap,
        "baselines": baselines,
        "listen_side": auth,
        "listen_cn": SIDE_CN[auth],
        "authoritative_file": baselines[auth]["file"],
        "lamp": auth_run["lamp"],
        "lamp_cn": auth_run["lamp_cn"],
        "ok": auth_run["ok"],
        "sides": sides,
        "divergence": div,
        "narrative": narrative,
    }


def _fmt_err(x: float) -> str:
    if x == 0.0:
        return "0"
    return f"{x:.3e}"


def _narrative(name: str, bl: dict[str, dict], auth: str, other: str,
               sides: dict[str, Any], div: dict[str, Any], cap: float) -> list[str]:
    a, b = bl["alpha"], bl["beta"]
    ar, orr = sides[auth], sides[other]
    lines = [
        f"基准身份·{name}：场次同时挂载两份对不齐的基准剖面——甲份={a['file']}"
        f"（sha256:{a['sha256'][:16]}），乙份={b['file']}（sha256:{b['sha256'][:16]}）；"
        f"本次听边为{ SIDE_CN[auth] }份（{auth}），帽内与并表只认 {a['file'] if auth == 'alpha' else b['file']}。",
        f"偏差叙述·截面相对所听{SIDE_CN[auth]}基准 {ar['file']}：最大绝对偏差 {_fmt_err(ar['max_abs_err'])}，"
        f"误差帽 {cap:g}；最大偏差格 列{ar['argmax_i']}/行{ar['argmax_j']}，超帽格 {ar['over_cells']} 个"
        + (f"（如 列{ar['over_list'][0][0]}/行{ar['over_list'][0][1]} 偏差 {_fmt_err(ar['over_list'][0][2])}）" if ar.get("over_list") else "")
        + "。",
        f"帽内裁定：{_fmt_err(ar['max_abs_err'])} {'≤' if ar['ok'] else '>'} 帽 {cap:g}，"
        f"故帽内灯{'过（绿灯 PASS）' if ar['ok'] else '灭（红灯 FAIL）'}——该结论仅由所听{SIDE_CN[auth]}份基准的偏差单独支撑。",
        f"对不齐对照（不改灯）：甲/乙两基准互差最大 {_fmt_err(div['max_diff'])} 于 列{div['cell_i']}/行{div['cell_j']}，"
        f"互差超帽格 {div['over_cells']} 个；未听的{SIDE_CN[other]}份本次裁定为{orr['lamp_cn']}"
        f"（最大偏差 {_fmt_err(orr['max_abs_err'])}，格 列{orr['argmax_i']}/行{orr['argmax_j']}），"
        f"按听边规矩它不得单独改灯。",
    ]
    return lines


def evaluate_all(side: str | None = None, write: bool = True) -> dict[str, Any]:
    side = normalize_side(side) or read_listen_side()
    fixtures = [evaluate_fixture(d, side=side) for d in discover_dual_fixtures()]
    matrix = []
    for f in fixtures:
        matrix.append({
            "fixture": f["fixture"],
            "listen_side": f["listen_side"],
            "listen_cn": f["listen_cn"],
            "alpha_lamp": f["sides"]["alpha"]["lamp"],
            "beta_lamp": f["sides"]["beta"]["lamp"],
            "alpha_lamp_cn": f["sides"]["alpha"]["lamp_cn"],
            "beta_lamp_cn": f["sides"]["beta"]["lamp_cn"],
            "authoritative_lamp": f["lamp"],
            "authoritative_lamp_cn": f["lamp_cn"],
            "alpha_cell": [f["sides"]["alpha"]["argmax_i"], f["sides"]["alpha"]["argmax_j"]],
            "beta_cell": [f["sides"]["beta"]["argmax_i"], f["sides"]["beta"]["argmax_j"]],
            "divergence_cell": [f["divergence"]["cell_i"], f["divergence"]["cell_j"]],
            "divergence_max": f["divergence"]["max_diff"],
        })
    report = {
        "title": "双基准听边核验",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "root": str(ROOT),
        "rule": "双基准只按持久化听边所指那份基准裁定帽内过灭与通关并表灯色；另一份仅作对照，不得单独改灯。单基准场次照旧规矩。",
        "listen_side": side,
        "listen_cn": SIDE_CN[side],
        "state_file": str(STATE_FILE),
        "state_token": STATE_FILE.read_text(encoding="utf-8").strip() if STATE_FILE.is_file() else None,
        "fixture_count": len(fixtures),
        "fixtures": fixtures,
        "matrix": matrix,
        "all_authoritative_pass": all(f["ok"] for f in fixtures) if fixtures else False,
        "lamp_swap_on_switch": all(
            m["alpha_lamp"] != m["beta_lamp"] for m in matrix
        ),
        "distinct_divergence_cells": sorted({tuple(m["divergence_cell"]) for m in matrix}),
    }
    if write:
        DUAL_RUN.mkdir(parents=True, exist_ok=True)
        REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        REPORT_TXT.write_text(render_text_report(report), encoding="utf-8")
    return report


def render_text_report(rep: dict[str, Any]) -> str:
    out: list[str] = []
    out.append("热格 · 双基准听边核验报告")
    out.append(f"生成时间 {rep['generated_at']}｜听边：{rep['listen_cn']}({rep['listen_side']})"
               f"｜状态文件 {Path(rep['state_file']).relative_to(rep['root'])}")
    out.append("规矩：" + rep["rule"])
    out.append("")
    for f in rep["fixtures"]:
        out.append(f"==== 场次 {f['fixture']}（网格 {f['grid']['nx']}x{f['grid']['ny']}，误差帽 {f['err_cap']:g}）====")
        out.extend(f["narrative"])
        out.append(f">> 帽内灯（所听{f['listen_cn']}）：{f['lamp_cn']} {f['lamp']}；"
                   f"两听对照：听甲={f['sides']['alpha']['lamp_cn']}，听乙={f['sides']['beta']['lamp_cn']}")
        out.append("")
    out.append("矩阵（换面即对调）：")
    out.append(f"{'场次':<16}{'听边':<6}{'听甲灯':<8}{'听乙灯':<8}{'权威灯':<8}{'甲偏差格':<12}{'乙偏差格':<12}{'基准对不齐格'}")
    for m in rep["matrix"]:
        out.append(
            f"{m['fixture']:<16}{m['listen_cn']+'('+m['listen_side']+')':<10}"
            f"{m['alpha_lamp_cn']+' '+m['alpha_lamp']:<10}{m['beta_lamp_cn']+' '+m['beta_lamp']:<10}"
            f"{m['authoritative_lamp_cn']+' '+m['authoritative_lamp']:<10}"
            f"{str(tuple(m['alpha_cell'])):<12}{str(tuple(m['beta_cell'])):<12}{tuple(m['divergence_cell'])}"
        )
    out.append("")
    out.append(f"当前听边下权威灯全过：{rep['all_authoritative_pass']}；"
               f"每场两听不同灯：{rep['lamp_swap_on_switch']}；"
               f"各场基准对不齐格：{rep['distinct_divergence_cells']}")
    out.append("换面命令：scripts/listen_side.sh beta   （或 alpha）；冷启后状态文件仍在，身份不变。")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- 对外视图

def dual_ref_view(side: str | None = None) -> dict[str, Any]:
    rep = evaluate_all(side)
    lines: list[str] = []
    for f in rep["fixtures"]:
        lines.extend(f["narrative"])
    for m in rep["matrix"]:
        lines.append(
            f"听边矩阵 {m['fixture']}：听甲→{m['alpha_lamp_cn']}（最大偏差格{m['alpha_cell']}）｜"
            f"听乙→{m['beta_lamp_cn']}（最大偏差格{m['beta_cell']}）｜"
            f"当前听{m['listen_cn']}，权威灯 {m['authoritative_lamp_cn']}"
        )
    table = {
        "headers": ["双基准场次", "当前听边", "听甲裁定", "听乙裁定", "权威灯色",
                    "甲侧偏差格(列,行)", "乙侧偏差格(列,行)", "两基准对不齐格(列,行)"],
        "rows": [
            [m["fixture"], f"{m['listen_cn']}({m['listen_side']})",
             f"{m['alpha_lamp_cn']} {m['alpha_lamp']}", f"{m['beta_lamp_cn']} {m['beta_lamp']}",
             f"{m['authoritative_lamp_cn']} {m['authoritative_lamp']}",
             str(tuple(m["alpha_cell"])), str(tuple(m["beta_cell"])), str(tuple(m["divergence_cell"]))]
            for m in rep["matrix"]
        ],
    }
    summary = (
        f"当前听边＝{rep['listen_cn']}({rep['listen_side']})："
        + "；".join(f"{m['fixture']} 权威灯{m['authoritative_lamp_cn']}" for m in rep["matrix"])
        + "。并表与帽内只跟所听边，另一份基准不改灯。"
    )
    return {
        "title": "双基准听边",
        "summary": summary,
        "lines": lines,
        "table": table,
        "ok": rep["all_authoritative_pass"],
        "listen": {"side": rep["listen_side"], "cn": rep["listen_cn"], "state_file": rep["state_file"]},
        "dual": rep,
    }


def set_listen_side(side: str) -> dict[str, Any]:
    canon = normalize_side(side)
    if canon not in ("alpha", "beta"):
        raise ValueError(f"未知听边：{side!r}（只接受 alpha/甲 或 beta/乙）")
    write_listen_side(canon)
    return dual_ref_view(canon)


# ---------------------------------------------------------------- CLI

def _main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "report"
    if cmd == "side":
        print(read_listen_side())
        return 0
    if cmd == "set-side":
        if len(argv) < 3:
            print("usage: dual_ref.py set-side <alpha|beta|甲|乙>", file=sys.stderr)
            return 2
        view = set_listen_side(argv[2])
        print(f"LISTEN_SIDE={view['listen']['side']}")
        print(f"STATE_FILE={view['listen']['state_file']}")
        for row in view["table"]["rows"]:
            print("MATRIX=" + " | ".join(row))
        print(f"ALL_AUTHORITATIVE_PASS={int(view['ok'])}")
        print(f"REPORT_JSON={REPORT_JSON}")
        print(f"REPORT_TXT={REPORT_TXT}")
        return 0
    if cmd == "resolve":
        # 供 scripts/run_cap_check.sh 使用：输出 "<side> <ref_filename>"
        if len(argv) < 3:
            print("usage: dual_ref.py resolve <fixture-dir>", file=sys.stderr)
            return 2
        fdir = Path(argv[2])
        if not fdir.is_absolute():
            fdir = ROOT / fdir
        side = read_listen_side()
        bl = load_baselines(fdir)
        ident = bl.get(side) or bl.get("alpha")
        if ident is None:
            print(f"NO_DUAL_BASELINE {fdir}", file=sys.stderr)
            return 3
        print(f"{side} {ident['file']}")
        return 0
    if cmd == "identity":
        print(json.dumps(identity_summary(), ensure_ascii=False, indent=2))
        return 0
    # default: report
    rep = evaluate_all()
    print(render_text_report(rep))
    print(f"REPORT_JSON={REPORT_JSON}")
    print(f"ALL_AUTHORITATIVE_PASS={int(rep['all_authoritative_pass'])}")
    print(f"LAMP_SWAP_ON_SWITCH={int(rep['lamp_swap_on_switch'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
