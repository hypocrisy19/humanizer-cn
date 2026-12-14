# -*- coding: utf-8 -*-
"""用现成的 humanizer Space 改写我们的稿子，再用朱雀 API 打分。

用法：python tools/test_space_humanizer.py eval/out/10_A.txt [eval/out/05_A.txt ...]
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from space_call import call  # noqa: E402
from zhuque_gw import classify  # noqa: E402


def score(t: str) -> float:
    body = classify(t).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


def main() -> None:
    for path in sys.argv[1:]:
        text = io.open(path, encoding="utf-8").read().strip()
        before = score(text)
        print(f"\n=== {path}  {len(text)}字  AI概率 {before:.4f}")
        try:
            res = call("humanize", [text])
            item = res[0] if res else {}
            out = (item.get("text") or "").strip()
        except Exception as exc:
            print("  调用失败:", type(exc).__name__, str(exc)[:200])
            continue

        if not out:
            print("  返回为空")
            continue
        after = score(out)
        print(f"  改写后 {len(out)}字  AI概率 {after:.4f}  "
              f"copy_rate={item.get('copy_rate')} 缺失数字={item.get('missing_numbers')}")
        print("  --- 改写结果（前 300 字）")
        print("  " + out[:300].replace("\n", "\n  "))
        io.open(f"data/space_{Path(path).stem}.txt", "w", encoding="utf-8").write(out)


if __name__ == "__main__":
    main()