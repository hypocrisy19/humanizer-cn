"""本地 12B humanizer 接入层。

模型是「文本续写」模型，必须用固定提示词格式（见模型卡 USAGE.zh.md），
不能用聊天接口；所以这里直接打 /v1/completions。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
BASE = os.getenv("HUMANIZER_LOCAL_BASE", "http://127.0.0.1:8081/v1")
MODEL = os.getenv("HUMANIZER_LOCAL_MODEL", "humanizer")

ZHUQUE_URL = "https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify"
ZHUQUE_KEY_FILE = ROOT / ".secrets" / "edgeone.json"

INSTR = """Rewrite the text below so it reads like a person wrote it, not a language model.

Reorganize it as you see fit. Vary sentence length on purpose. Cut hedging,
throat-clearing, and any sentence that only announces what comes next.
Prefer the concrete word over the abstract one. It is fine to sound uneven.

Every fact, number, unit, date, name and quotation must survive unchanged.
Write in the same language as the draft."""


def build_prompt(draft: str, extra: str = "") -> str:
    instr = INSTR if not extra.strip() else f"{INSTR}\n\n{extra.strip()}"
    return f"{instr}\n\n{draft.strip()}\n\n### Rewritten:\n\n"


def server_up(timeout: float = 3.0) -> bool:
    try:
        r = httpx.get("http://127.0.0.1:8081/health", timeout=timeout, trust_env=False)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


def _generate_one(text: str, timeout: float = 1800,
                  temperature: float = 1.0, top_p: float = 0.95,
                  extra: str = "") -> str:
    """生成一个改写版本（流式收，避免长请求被掐断）。"""
    payload = {
        "model": MODEL,
        "prompt": build_prompt(text, extra),
        "temperature": temperature,
        "top_p": top_p,
        "top_k": 0,
        "min_p": 0.0,
        "repeat_penalty": 1.0,
        "max_tokens": 1200,
        "stream": True,
    }
    out: list[str] = []
    with httpx.Client(timeout=timeout, trust_env=False) as c:
        with c.stream("POST", f"{BASE.rstrip('/')}/completions", json=payload) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.startswith("data: "):
                    continue
                chunk = line[6:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    data = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                piece = (data.get("choices") or [{}])[0].get("text") or ""
                if piece:
                    out.append(piece)
    return "".join(out).strip()


def generate(text: str, timeout: float = 1800,
             temperature: float = 1.0, top_p: float = 0.95,
             extra: str = "") -> str:
    """改写整篇：长文自动分块，逐块改写后拼接。extra 用于追加额外指令。"""
    from .chunking import split_chunks

    chunks = split_chunks(text)
    if len(chunks) <= 1:
        return _generate_one(text, timeout=timeout, temperature=temperature,
                             top_p=top_p, extra=extra)

    parts: list[str] = []
    for i, chunk in enumerate(chunks, 1):
        out = _generate_one(chunk, timeout=timeout, temperature=temperature,
                            top_p=top_p, extra=extra)
        if out:
            parts.append(out)
    return "\n\n".join(parts)


def _zhuque_key() -> str:
    for name in ("MAKERS_AIG_KEY", "MAKERS_MODELS_KEY"):
        val = os.getenv(name, "").strip()
        if val:
            return val
    if ZHUQUE_KEY_FILE.exists():
        try:
            data = json.loads(ZHUQUE_KEY_FILE.read_text(encoding="utf-8"))
            return (data.get("api_key") or data.get("key") or "").strip()
        except (OSError, json.JSONDecodeError):
            return ""
    return ""


def score(text: str, timeout: float = 60) -> tuple[float | None, int | None]:
    """调朱雀打分：(AI 概率, label)。没有 key 或失败时返回 (None, None)。"""
    key = _zhuque_key()
    if not key:
        return None, None
    try:
        r = httpx.post(ZHUQUE_URL, headers={"Authorization": f"Bearer {key}",
                                            "Content-Type": "application/json"},
                       json={"text": text, "is_merge": True}, timeout=timeout)
        body = r.json()
    except (httpx.HTTPError, ValueError):
        return None, None
    if not isinstance(body, dict) or body.get("status") != "success":
        return None, None
    segs = body.get("segment_labels") or []
    return float(body.get("softmax_confidence") or 0), (segs[0]["label"] if segs else -1)