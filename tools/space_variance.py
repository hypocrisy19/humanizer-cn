# -*- coding: utf-8 -*-
"""同一篇稿子多次调用现成 humanizer，看分数分布（判断稳不稳定）。

用法：python tools/space_variance.py eval/out/10_A.txt [次数]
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


def score(t: str) -> tuple[float, int]:
    body = classify(t).get("body") or {}
    segs = body.get("segment_labels") or []
    return float(body.get("softmax_confidence") or 0), (segs[0]["label"] if segs else -1)


def main() -> None:
    path = sys.argv[1]
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    text = io.open(path, encoding="utf-8").read().strip()
    base, base_label = score(text)
    print(f"{path} 原文 {len(text)}字 AI概率 {base:.4f} label={base_label}\n")

    scores = []
    for i in range(rounds):
        res = call("humanize", [text])
        item = res[0] if res else {}
        out = (item.get("text") or "").strip()
        if not out:
            print(f"  第{i + 1}次：空结果")
            continue
        s, label = score(out)
        scores.append(s)
        print(f"  第{i + 1}次：{s:.4f} label={label} {len(out)}字 "
              f"copy={item.get('copy_rate')} trunc={item.get('truncated')}", flush=True)

    if scores:
        print(f"\n最低 {min(scores):.4f}  中位 {statistics.median(scores):.4f}  最高 {max(scores):.4f}")


if __name__ == "__main__":
    main()