# -*- coding: utf-8 -*-
"""采样参数扫描：换个温度，能不能救回"怎么跑都 0.99"的文章？

针对 01_A（远程办公，历史上 0.9997 / 0.9999）。
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app.local import generate, server_up  # noqa: E402
from app.quality import missing_facts, style_flags  # noqa: E402
from zhuque_gw import classify  # noqa: E402


def score(text: str) -> float:
    body = classify(text).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


def main() -> None:
    if not server_up():
        sys.exit("本地服务没启动")

    target = io.open(ROOT / "eval/out/01_A.txt", encoding="utf-8").read().strip()
    print(f"文章：01_A  {len(target)} 字")
    print(f"原文分：{score(target):.4f}\n")

    temps = [0.6, 0.8, 1.0, 1.2, 1.4]
    rows = []
    for temp in temps:
        started = time.time()
        try:
            out = generate(target, temperature=temp)
        except Exception as exc:
            print(f"T={temp}: 失败 {type(exc).__name__}: {str(exc)[:100]}")
            continue
        if not out:
            print(f"T={temp}: 空结果")
            continue
        s = score(out)
        miss = missing_facts(target, out)
        flags = style_flags(out)
        rows.append({"temperature": temp, "score": s, "chars": len(out),
                     "missing": miss, "flags": flags,
                     "seconds": round(time.time() - started, 1)})
        print(f"T={temp:<4} {s:.4f}  {len(out)}字  {time.time() - started:.0f}s"
              + (f"  缺{miss}" if miss else "")
              + (f"  {flags}" if flags else ""), flush=True)

    out_path = ROOT / "data" / "exp_sampling.json"
    out_path.write_text(json.dumps({"article": "01_A", "rows": rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    if rows:
        best = min(rows, key=lambda r: r["score"])
        print(f"\n最低：T={best['temperature']} → {best['score']:.4f}")
        print(f"通过率：{sum(1 for r in rows if r['score'] < 0.5)}/{len(rows)}")
    print(f"结果已存 {out_path}")


if __name__ == "__main__":
    main()