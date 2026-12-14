"""改写流水线：规则 / 大模型 / 混合三种引擎，统一产出前后对比。"""

from __future__ import annotations

import time

from .analyzer import analyze
from .diffutil import diff_blocks
from .llm import LLMClient, LLMError
from .rules import apply_rules, describe

ENGINE_LABELS = {
    "rule": "规则引擎（离线）",
    "llm": "大模型改写",
    "hybrid": "混合：大模型 + 规则收尾",
    "local": "本地 12B（人味改写）",
}


def _apply_rule_stage(text: str, strength: float, whitelist: list[str] | None = None):
    new, applied = apply_rules(text, strength, whitelist=whitelist)
    if not new.strip():
        return text, {}
    return new, applied


def rewrite(text: str, engine: str = "rule", strength: float = 0.6,
            client: LLMClient | None = None, whitelist: list[str] | None = None,
            polish: bool = True) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("文本为空")

    started = time.time()
    notes: list[str] = []
    applied: dict[str, int] = {}
    used = engine
    current = text

    if engine in ("llm", "hybrid"):
        if client is None or not client.configured:
            if engine == "llm":
                raise ValueError("大模型未配置：请先在设置里填写 Base URL 与模型名")
            used = "rule"
            notes.append("大模型未配置，已自动回退到规则引擎")
        else:
            try:
                current, missing = client.rewrite(current, strength=strength,
                                                  whitelist=whitelist, polish=polish)
                notes.append(f"{client.model} 已完成改写")
                if not polish:
                    notes.append("精修已关闭（单轮改写）")
                if missing:
                    notes.append("白名单词没保住：" + "、".join(missing) + "（调低力度或手动补）")
            except LLMError as exc:
                if engine == "llm":
                    raise ValueError(str(exc)) from exc
                used = "rule"
                notes.append(f"大模型调用失败（{exc}），已回退到规则引擎")

    if used == "rule":
        current, applied = _apply_rule_stage(current, strength, whitelist)
    elif used == "hybrid":
        # 大模型已处理句式和用词，规则只做低强度收尾
        current, applied = _apply_rule_stage(current, min(0.7, 0.25 + strength * 0.45), whitelist)

    before = analyze(text)
    after = analyze(current)

    deltas = {}
    before_map = {f["id"]: f for f in before["features"]}
    for f in after["features"]:
        old = before_map.get(f["id"])
        if old:
            deltas[f["id"]] = f["score"] - old["score"]

    return {
        "text": current,
        "original": text,
        "engine": used,
        "engine_label": ENGINE_LABELS.get(used, used),
        "requested_engine": engine,
        "strength": round(float(strength), 2),
        "before": before,
        "after": after,
        "delta": before["score"] - after["score"],
        "feature_deltas": deltas,
        "applied": applied,
        "applied_labels": describe(applied),
        "notes": notes,
        "diff": diff_blocks(text, current),
        "elapsed_ms": int((time.time() - started) * 1000),
    }