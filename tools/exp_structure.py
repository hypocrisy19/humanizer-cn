# -*- coding: utf-8 -*-
"""结构指令对照：01_A 换温度无效，那"让它重排结构"有没有用？

三个变体，同一篇、同一温度 1.0：
  A 原提示词
  B 打散并列结构
  C 按一个具体场景重排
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

STRIKE = ("The draft may be organized as a list of parallel points. Break that structure: "
          "merge, reorder, or drop points so it reads as continuous prose rather than an "
          "enumeration. Do not add any new facts.")

REORDER = ("Do not preserve the draft's order. Rebuild it around one concrete scene or moment, "
           "then let the general points follow from it. Do not add any new facts or numbers.")


def score(text: str) -> float:
    body = classify(text).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


def main() -> None:
    if not server_up():
        sys.exit("本地服务没启动")

    target = io.open(ROOT / "eval/out/01_A.txt", encoding="utf-8").read().strip()
    print(f"01_A {len(target)} 字，原文 {score(target):.4f}\n", flush=True)

    rows = []
    for name, extra in {"A 原提示词": "", "B 打散并列": STRIKE, "C 场景重排": REORDER}.items():
        started = time.time()
        try:
            out = generate(target, extra=extra)
        except Exception as exc:
            print(f"{name}: 失败 {type(exc).__name__}: {str(exc)[:90]}", flush=True)
            continue
        if not out:
            print(f"{name}: 空结果", flush=True)
            continue
        s = score(out)
        miss = missing_facts(target, out)
        rows.append({"variant": name, "score": s, "chars": len(out), "missing": miss,
                     "flags": style_flags(out), "seconds": round(time.time() - started, 1),
                     "text": out})
        print(f"{name:10s} {s:.4f}  {len(out)}字  {time.time() - started:.0f}s"
              + (f"  缺{miss}" if miss else ""), flush=True)
        print(f"    {out[:80]}", flush=True)

    (ROOT / "data" / "exp_structure_prompt.json").write_text(
        json.dumps({"article": "01_A", "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    if rows:
        best = min(rows, key=lambda r: r["score"])
        print(f"\n最低：{best['variant']} → {best['score']:.4f}", flush=True)


if __name__ == "__main__":
    main()