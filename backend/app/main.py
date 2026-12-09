"""
热格控制面：只回 title/summary/lines/table/report/ok 与双基准可核结果块，
禁止把原始结构包甩给页面。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from harness import suite

app = FastAPI(title="热格", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 除页面常规字段外，双基准核验需要对外交出的两份可核结果：
# baselines=场次装载上的基准身份；dual=相对所听基准的偏差叙述与灯矩阵。
_EXTRA_KEYS = ("baselines", "listen", "dual", "dual_table")


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    for key in _EXTRA_KEYS:
        if payload.get(key) is not None:
            out[key] = payload[key]
    return out


class ListenBody(BaseModel):
    side: str


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "热格控制面可用",
            "lines": ["二维热传导格网观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/grid")
def api_grid():
    return ui_only(suite.catalog_view())


@app.post("/api/profile")
def api_profile():
    return ui_only(suite.run_solve())


@app.get("/api/error")
def api_error():
    return ui_only(suite.error_view())


@app.get("/api/boundary")
def api_boundary():
    return ui_only(suite.boundary_view())


@app.get("/api/sources")
def api_sources():
    return ui_only(suite.sources_view())


@app.post("/api/memory")
def api_memory():
    return ui_only(suite.asan_view())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.suite_view())


@app.post("/api/dual")
def api_dual():
    return ui_only(suite.dual_slot_view())


@app.post("/api/batch")
def api_batch():
    return ui_only(suite.batch_fields_view())


@app.get("/api/listen")
def api_listen_get():
    """双基准听边现状：基准身份 + 偏差叙述 + 甲乙灯矩阵（不换面）。"""
    return ui_only(suite.dual_ref_view())


@app.post("/api/listen")
def api_listen_set(body: ListenBody):
    """听边换面：持久化 alpha(甲)/beta(乙)，两对双基准过灭随之对调。"""
    return ui_only(suite.set_dual_listen_view(body.side))


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
