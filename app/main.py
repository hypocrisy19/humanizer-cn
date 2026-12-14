"""FastAPI 入口：静态页面 + 分析 / 改写 / 配置接口。"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, history, local
from .analyzer import analyze
from .batch import process_text
from .config import DATA_DIR, ROOT, load_config, public_config, save_config
from .llm import LLMClient, LLMError
from .pipeline import rewrite as run_rewrite
from .providers import PROVIDERS
from .quality import missing_facts, negation_drift, style_flags

WEB_DIR = ROOT / "web"
MAX_CHARS = 20000

logger = logging.getLogger("humanizer")

app = FastAPI(title="人味工坊 Humanizer", version=__version__)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


# ---------------------------------------------------------------- 请求体

class TextIn(BaseModel):
    text: str = Field(default="", max_length=MAX_CHARS)


class RewriteIn(TextIn):
    engine: str = Field(default="rule")
    strength: float = Field(default=0.6, ge=0.0, le=1.0)


class ConfigIn(BaseModel):
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    temperature: float | None = None
    clear_key: bool = False
    whitelist: list[str] | None = None
    polish: bool | None = None


class ModelsIn(BaseModel):
    base_url: str | None = None
    api_key: str | None = None


class LocalIn(BaseModel):
    text: str = Field(default="", max_length=MAX_CHARS)
    n: int = Field(default=2, ge=1, le=5)


class LocalSaveIn(BaseModel):
    original: str = Field(default="", max_length=MAX_CHARS)
    text: str = Field(default="", max_length=MAX_CHARS)
    score: float | None = None
    seconds: float | None = None
    index: int | None = None


class BatchFile(BaseModel):
    name: str = Field(..., max_length=200)
    text: str = Field(default="", max_length=MAX_CHARS)


class BatchIn(BaseModel):
    files: list[BatchFile] = Field(default_factory=list)
    n: int = Field(default=2, ge=1, le=3)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)


# ---------------------------------------------------------------- 页面

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


# ---------------------------------------------------------------- 接口

@app.get("/api/health")
def health() -> dict:
    cfg = load_config()
    return {
        "ok": True,
        "version": __version__,
        "llm_configured": LLMClient(cfg).configured,
        "model": cfg.get("model", ""),
    }


@app.get("/api/sample")
def sample() -> dict:
    path = DATA_DIR / "sample_ai.txt"
    if path.exists():
        return {"text": path.read_text(encoding="utf-8").strip()}
    return {"text": ""}


@app.post("/api/analyze")
def api_analyze(body: TextIn) -> dict:
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="文本为空")
    return analyze(body.text)


@app.post("/api/rewrite")
def api_rewrite(body: RewriteIn) -> dict:
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="文本为空")
    if body.engine not in ("rule", "llm", "hybrid"):
        raise HTTPException(status_code=400, detail=f"未知引擎：{body.engine}")
    if len(body.text) > MAX_CHARS:
        raise HTTPException(status_code=400, detail=f"文本超过 {MAX_CHARS} 字")
    cfg = load_config()
    try:
        result = run_rewrite(body.text, body.engine, body.strength, LLMClient(cfg),
                             whitelist=cfg.get("whitelist") or [],
                             polish=bool(cfg.get("polish", False)))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        result["id"] = history.save_result(result)
    except Exception as exc:  # 历史库写失败不应该影响改写本身
        logger.warning("保存历史失败：%s", exc)
        result["id"] = None
    return result


@app.get("/api/config")
def api_get_config() -> dict:
    return public_config()


@app.get("/api/providers")
def api_providers() -> dict:
    return {"items": PROVIDERS}


@app.post("/api/models")
def api_models(body: ModelsIn) -> dict:
    cfg = load_config()
    if body.base_url:
        cfg["base_url"] = body.base_url.strip()
    if body.api_key:
        cfg["api_key"] = body.api_key.strip()
    try:
        return LLMClient(cfg).list_models()
    except LLMError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/config")
def api_put_config(body: ConfigIn) -> dict:
    patch: dict = {}
    if body.base_url is not None:
        patch["base_url"] = body.base_url.strip()
    if body.model is not None:
        patch["model"] = body.model.strip()
    if body.temperature is not None:
        patch["temperature"] = max(0.0, min(2.0, body.temperature))
    if body.clear_key:
        patch["api_key"] = ""
    elif body.api_key:
        patch["api_key"] = body.api_key.strip()
    if body.whitelist is not None:
        patch["whitelist"] = [t.strip() for t in body.whitelist if t and t.strip()][:200]
    if body.polish is not None:
        patch["polish"] = bool(body.polish)
    save_config(patch)
    return public_config()


# ---------------------------------------------------------------- 本地 12B

@app.get("/api/local/status")
def api_local_status() -> dict:
    return {"up": local.server_up(), "base": local.BASE, "model": local.MODEL}


def _sse(payload: dict) -> str:
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


@app.post("/api/local/stream")
def api_local_stream(body: LocalIn) -> StreamingResponse:
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="文本为空")
    if not local.server_up():
        raise HTTPException(status_code=400, detail="本地模型服务没启动，先运行 tools\\start_llama.bat")

    def events():
        yield _sse({"type": "start", "n": body.n, "chars": len(text)})
        results = []
        for i in range(body.n):
            started = time.time()
            try:
                out = local.generate(text)
            except Exception as exc:  # 单版失败不影响其它版本
                yield _sse({"type": "error", "index": i + 1, "message": f"{type(exc).__name__}: {exc}"})
                continue
            if not out:
                yield _sse({"type": "error", "index": i + 1, "message": "空结果"})
                continue
            s, label = local.score(out)
            item = {
                "type": "candidate",
                "index": i + 1,
                "text": out,
                "chars": len(out),
                "score": s,
                "label": label,
                "missing": missing_facts(text, out),
                "negation": negation_drift(text, out),
                "flags": style_flags(out),
                "seconds": round(time.time() - started, 1),
            }
            results.append(item)
            yield _sse(item)

        best = None
        if results:
            complete = [r for r in results if not r["missing"]] or results
            clean = [r for r in complete if not r["flags"]] or complete
            scored = [r for r in clean if r["score"] is not None]
            if scored:
                best = min(scored, key=lambda r: r["score"])["index"]
            else:
                best = clean[0]["index"]
        yield _sse({"type": "done", "best": best, "count": len(results)})

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/local/save")
def api_local_save(body: LocalSaveIn) -> dict:
    """把网页里采用的那一版写进历史记录。"""
    original = (body.original or "").strip()
    text = (body.text or "").strip()
    if not original or not text:
        raise HTTPException(status_code=400, detail="原文或改写稿为空")

    notes = []
    if body.index is not None:
        notes.append(f"第 {body.index} 版")
    if body.score is not None:
        notes.append(f"朱雀 AI 概率 {body.score:.4f}")

    result = {
        "text": text,
        "original": original,
        "engine": "local",
        "strength": 0.0,
        "before": analyze(original),
        "after": analyze(text),
        "applied": {},
        "notes": notes,
        "elapsed_ms": int((body.seconds or 0) * 1000),
    }
    try:
        record_id = history.save_result(result)
    except Exception as exc:  # 历史写失败不该挡住采用
        logger.warning("保存本地改写失败：%s", exc)
        raise HTTPException(status_code=500, detail="写入历史失败") from exc
    return {"ok": True, "id": record_id}


@app.post("/api/batch/stream")
def api_batch_stream(body: BatchIn) -> StreamingResponse:
    if not body.files:
        raise HTTPException(status_code=400, detail="没有文件")
    if len(body.files) > 60:
        raise HTTPException(status_code=400, detail="一次最多 60 个文件")
    if not local.server_up():
        raise HTTPException(status_code=400,
                            detail="本地模型服务没启动，先运行 tools\\start_llama.bat")

    def events():
        total = len(body.files)
        yield _sse({"type": "start", "total": total})
        rows = []
        for i, item in enumerate(body.files, 1):
            text = (item.text or "").strip()
            if not text:
                row = {"index": i, "name": item.name, "error": "空文件"}
                rows.append(row)
                yield _sse({"type": "file", **row})
                continue

            yield _sse({"type": "file_start", "index": i, "name": item.name,
                        "chars": len(text)})
            try:
                result = process_text(text, n=body.n, threshold=body.threshold)
            except Exception as exc:
                row = {"index": i, "name": item.name,
                       "error": f"{type(exc).__name__}: {exc}"}
                rows.append(row)
                yield _sse({"type": "file", **row})
                continue

            best = result["best"] or {}
            row = {
                "index": i,
                "name": item.name,
                "chars": len(text),
                "base": result["base_score"],
                "score": best.get("score"),
                "label": best.get("label"),
                "passed": result["passed"],
                "missing": best.get("missing", []),
                "flags": best.get("flags", []),
                "text": best.get("text", ""),
            }
            rows.append(row)
            yield _sse({"type": "file", **row})

        yield _sse({"type": "done", "total": total,
                    "passed": sum(1 for r in rows if r.get("passed"))})

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/config/test")
def api_test_config() -> dict:
    try:
        return LLMClient(load_config()).test()
    except LLMError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------- 历史记录

@app.get("/api/history")
def api_history(limit: int = 50, offset: int = 0) -> dict:
    return {"items": history.list_records(limit, offset), "total": history.count_records()}


@app.delete("/api/history")
def api_history_clear() -> dict:
    return {"ok": True, "deleted": history.clear_history()}


@app.get("/api/history/{record_id}")
def api_history_item(record_id: int) -> dict:
    record = history.get_record(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


@app.delete("/api/history/{record_id}")
def api_history_delete(record_id: int) -> dict:
    if not history.delete_record(record_id):
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True}


def main() -> None:  # pragma: no cover - 便于 python -m app.main
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8848, reload=False)


if __name__ == "__main__":  # pragma: no cover
    main()