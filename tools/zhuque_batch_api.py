# -*- coding: utf-8 -*-
"""用朱雀 API 批量检测 eval/out 里的稿子，输出连续分数。

用法：
    python tools/zhuque_batch_api.py            # 跑 A/C 全部
    python tools/zhuque_batch_api.py 05_C 09_C  # 跑指定
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "eval" / "out"
RESULT_FILE = ROOT / "eval" / "api_results.json"

LABEL_NAME = {"0": "人工", "1": "AI", "2": "疑似"}


def run_one(item: str) -> dict:
    path = OUT_DIR / f"{item}.txt"
    text = io.open(path, encoding="utf-8").read().strip()
    started = time.time()
    res = classify(text)
    elapsed = int((time.time() - started) * 1000)
    body = res.get("body") or {}
    if res.get("status") != 200 or body.get("status") != "success":
        return {"item": item, "chars": len(text), "error": json.dumps(body, ensure_ascii=False)[:200]}

    segs = body.get("segment_labels") or []
    return {
        "item": item,
        "chars": len(text),
        "ai_prob": body.get("softmax_confidence"),
        "ratio": body.get("ratio_confidence"),
        "labels": body.get("labels_ratio"),
        "seg_count": len(segs),
        "seg_labels": [s.get("label") for s in segs],
        "seg_conf": [round(float(s.get("conf") or 0), 4) for s in segs],
        "ms": elapsed,
    }


def main() -> None:
    args = sys.argv[1:]
    if args:
        items = args
    else:
        items = [f"{sid:02d}_{kind}" for sid in range(1, 11) for kind in ("A", "C")]

    rows = []
    for item in items:
        r = run_one(item)
        rows.append(r)
        if r.get("error"):
            print(f"{item:<6} 错误 {r['error'][:80]}")
        else:
            lab = "/".join(str(x) for x in r["seg_labels"][:6])
            print(f"{item:<6} {r['chars']:>4}字  AI概率 {r['ai_prob']:.4f}  "
                  f"ratio {r['ratio']}  分段 {lab}  {r['ms']}ms", flush=True)

    old = []
    if RESULT_FILE.exists():
        try:
            old = json.loads(RESULT_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = []
    merged = {r["item"]: r for r in old if r.get("item")}
    merged.update({r["item"]: r for r in rows})
    RESULT_FILE.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=2),
                           encoding="utf-8")
    print(f"\n已写入 {RESULT_FILE}")


if __name__ == "__main__":
    main()