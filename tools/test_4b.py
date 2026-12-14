# -*- coding: utf-8 -*-
"""测 4B 的 open-humanizer 能不能用（更小，能跑在 4GB 显卡上）。

用法：python tools/test_4b.py eval/out/10_A.txt
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from space_call import call  # noqa: E402
from zhuque_gw import classify  # noqa: E402

SPACE4B = "https://akhaliq-open-humanizer-4b-demo.hf.space"


def score(t: str) -> float:
    body = classify(t).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


text = io.open(sys.argv[1], encoding="utf-8").read().strip()
print(f"原文 {len(text)}字  AI概率 {score(text):.4f}\n")

for i in range(3):
    try:
        res = call("humanize", [text], space=SPACE4B)
    except Exception as exc:
        print(f"第{i + 1}次 失败 {type(exc).__name__}: {str(exc)[:120]}")
        continue
    out = res[0] if res else ""
    if isinstance(out, dict):
        out = out.get("text", "")
    out = (out or "").strip()
    if not out:
        print(f"第{i + 1}次 空结果 {str(res)[:120]}")
        continue
    print(f"第{i + 1}次 {score(out):.4f}  {len(out)}字")
    print("  " + out[:200].replace("\n", "\n  "))
    io.open(f"data/4b_{i + 1}.txt", "w", encoding="utf-8").write(out)