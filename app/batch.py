"""批量改写核心：对一篇文章生成多版、打分、质检、挑选。

CLI（tools/batch.py、tools/run_article.py）和网页共用同一套判定逻辑。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from .local import generate as default_generate
from .local import score as default_score
from .quality import missing_facts, negation_drift, style_flags

DEFAULT_THRESHOLD = 0.5


def _pick(candidates: list[dict]) -> dict | None:
    """事实完整 → 否定词没丢 → 没风格问题 → 分数最低。"""
    valid = [c for c in candidates if "text" in c]
    if not valid:
        return None
    complete = [c for c in valid if not c["missing"]] or valid
    neg_ok = [c for c in complete if not c.get("negation")] or complete
    clean = [c for c in neg_ok if not c["flags"]] or neg_ok
    scored = [c for c in clean if c["score"] is not None]
    if scored:
        return min(scored, key=lambda c: c["score"])
    return clean[0]


def process_text(text: str, n: int = 3, threshold: float = DEFAULT_THRESHOLD,
                 gen: Callable[[str], str] | None = None,
                 scorer: Callable[[str], tuple] | None = None,
                 on_candidate: Callable[[dict], None] | None = None) -> dict:
    """返回 {original, base_score, base_label, candidates, best, passed}。"""
    gen = gen or default_generate
    scorer = scorer or default_score
    original = (text or "").strip()
    if not original:
        raise ValueError("文本为空")

    base_score, base_label = scorer(original)
    candidates: list[dict] = []

    for i in range(n):
        started = time.time()
        try:
            out = gen(original)
        except Exception as exc:  # 单版失败不影响其它版本
            item = {"index": i + 1, "error": f"{type(exc).__name__}: {exc}"}
            candidates.append(item)
            if on_candidate:
                on_candidate(item)
            continue
        if not out:
            item = {"index": i + 1, "error": "空结果"}
            candidates.append(item)
            if on_candidate:
                on_candidate(item)
            continue

        s, label = scorer(out)
        item = {
            "index": i + 1,
            "text": out,
            "chars": len(out),
            "score": s,
            "label": label,
            "missing": missing_facts(original, out),
            "negation": negation_drift(original, out),
            "flags": style_flags(out),
            "seconds": round(time.time() - started, 1),
        }
        candidates.append(item)
        if on_candidate:
            on_candidate(item)

    best = _pick(candidates)
    passed = bool(best and best.get("score") is not None and best["score"] < threshold)
    return {
        "original": original,
        "base_score": base_score,
        "base_label": base_label,
        "candidates": candidates,
        "best": best,
        "passed": passed,
        "threshold": threshold,
    }


def process_file(path: Path, **kwargs) -> dict:
    text = path.read_text(encoding="utf-8").strip()
    result = process_text(text, **kwargs)
    result["file"] = str(path)
    result["source_chars"] = len(text)
    return result