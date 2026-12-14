# -*- coding: utf-8 -*-
"""Best-of-N 实验：同一篇生成多个改写变体，逐個用朱雀打分，看搜索空间里到底有没有低分。

用法：python tools/best_of_n.py eval/out/10_A.txt
"""
from __future__ import annotations

import io
import statistics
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

# 混合不同引擎与力度，制造多样性
CONFIGS = [
    ("hybrid", 0.50), ("hybrid", 0.60), ("hybrid", 0.70), ("hybrid", 0.80),
    ("hybrid", 0.90), ("llm", 0.60), ("llm", 0.75), ("llm", 0.90),
    ("hybrid", 0.55), ("hybrid", 0.65), ("llm", 0.85), ("hybrid", 0.95),
]


def score(t: str) -> float:
    body = classify(t).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


def main() -> None:
    base = score(text)
    print(f"原文 {SRC}：{base:.4f}\n")

    c = httpx.Client(base_url=BASE, timeout=300)
    scores = []
    for engine, strength in CONFIGS:
        res = c.post("/api/rewrite", json={"text": text, "engine": engine,
                                           "strength": strength}).json()
        s = score(res["text"])
        scores.append(s)
        print(f"{engine}-{strength:.2f}  {s:.4f}  {len(res['text'])}字", flush=True)

    print(f"\n样本 {len(scores)}  最低 {min(scores):.4f}  中位 {statistics.median(scores):.4f}  "
          f"最高 {max(scores):.4f}  均值 {statistics.mean(scores):.4f}")


if __name__ == "__main__":
    main()