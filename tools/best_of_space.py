# -*- coding: utf-8 -*-
"""对现成 humanizer 做 best-of-N：多次生成，用朱雀分数挑最好的。

用法：python tools/best_of_space.py eval/out/10_A.txt [目标次数]
"""
from __future__ import annotations

import io
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from space_call import call  # noqa: E402
from zhuque_gw import classify  # noqa: E402

WANT = int(sys.argv[2]) if len(sys.argv) > 2 else 5


def score(t: str) -> tuple[float, int]:
    body = classify(t).get("body") or {}
    segs = body.get("segment_labels") or []
    return float(body.get("softmax_confidence") or 0), (segs[0]["label"] if segs else -1)


text = io.open(sys.argv[1], encoding="utf-8").read().strip()
base, _ = score(text)
print(f"原文 {len(text)}字  AI概率 {base:.4f}\n")

results = []
attempts = 0
while len(results) < WANT and attempts < WANT * 3:
    attempts += 1
    try:
        res = call("humanize", [text])
        item = res[0] if res else {}
        out = (item.get("text") or "").strip()
    except Exception as exc:
        print(f"  第{attempts}次 调用异常 {type(exc).__name__}")
        continue
    if not out:
        print(f"  第{attempts}次 空结果")
        continue
    s, label = score(out)
    results.append((s, label, out))
    print(f"  第{attempts}次 {s:.4f} label={label} {len(out)}字 copy={item.get('copy_rate')}", flush=True)

if results:
    scores = [r[0] for r in results]
    print(f"\n有效 {len(results)} 次  最低 {min(scores):.4f}  中位 {statistics.median(scores):.4f}  "
          f"最高 {max(scores):.4f}")
    best = min(results, key=lambda r: r[0])
    io.open("data/space_best.txt", "w", encoding="utf-8").write(best[2])
    print("最好的一版已存到 data/space_best.txt")