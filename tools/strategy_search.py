# -*- coding: utf-8 -*-
"""改写策略搜索：对同一篇稿子跑多种改写配置，逐次用朱雀 API 打分。

用法：python tools/strategy_search.py eval/out/10_A.txt
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402

BASE = "http://127.0.0.1:8848"
SRC = sys.argv[1] if len(sys.argv) > 1 else "eval/out/10_A.txt"
text = io.open(SRC, encoding="utf-8").read().strip()

EXPERIMENTS = [
    ("hybrid-0.50", "hybrid", 0.50, None),
    ("hybrid-0.65", "hybrid", 0.65, None),
    ("hybrid-0.80", "hybrid", 0.80, None),
    ("hybrid-0.95", "hybrid", 0.95, None),
    ("llm-0.95", "llm", 0.95, None),
    ("hybrid-0.80-v4pro", "hybrid", 0.80, "deepseek-v4-pro"),
]


def score(t: str) -> tuple[float, int, int]:
    r = classify(t)
    b = r.get("body") or {}
    segs = b.get("segment_labels") or []
    label = segs[0]["label"] if segs else -1
    return float(b.get("softmax_confidence") or 0), label, len(t)


def main() -> None:
    orig_score, orig_label, orig_len = score(text)
    print(f"原文 {SRC}：AI概率 {orig_score:.4f} label={orig_label} {orig_len}字\n")

    c = httpx.Client(base_url=BASE, timeout=300)
    original_cfg = c.get("/api/config").json()
    rows = []
    try:
        for name, engine, strength, model in EXPERIMENTS:
            if model:
                c.put("/api/config", json={"model": model})
            res = c.post("/api/rewrite", json={"text": text, "engine": engine,
                                               "strength": strength}).json()
            out = res["text"]
            prob, label, n = score(out)
            rows.append((name, prob, label, n, res["elapsed_ms"]))
            print(f"{name:<20} AI概率 {prob:.4f}  label={label}  {n}字  "
                  f"改写 {res['elapsed_ms']}ms", flush=True)
            if model:
                c.put("/api/config", json={"model": original_cfg["model"]})
    finally:
        c.put("/api/config", json={"model": original_cfg["model"]})

    rows.sort(key=lambda r: r[1])
    print("\n按 AI 概率从低到高：")
    for name, prob, label, n, ms in rows:
        print(f"  {name:<20} {prob:.4f}  label={label}")


if __name__ == "__main__":
    main()