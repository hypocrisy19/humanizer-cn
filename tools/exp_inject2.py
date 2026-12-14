# -*- coding: utf-8 -*-
"""对照实验第二轮：用现代白话的低分改写稿做基准，并重复测噪声。"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402


def score(text: str) -> float:
    body = classify(text).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


CONTROL = ("这段材料来自公开报道，时间跨度大约三个月。文中的几个案例分别发生在不同城市，"
           "细节上有些出入，受访者的说法也不完全一致。")

ZQ2 = ("通过优化审批流程，团队实现了交付周期的缩短。通过引入自动化工具，项目实现了人力成本的下降。"
       "通过建立反馈机制，产品实现了用户满意度的提升。")

ZQ1 = ("改造完成之后，产能提升了12%。上线三个月后，退货率降低了8%。"
       "试点期间，客单价增长了9%，复购率同比提升6%。")

ZQ5 = ("一是流程更顺畅，二是成本更可控，三是响应更及时。这三个方面互相支撑，共同构成了完整的能力体系。")


def main() -> None:
    base = io.open(ROOT / "data/local_03.txt", encoding="utf-8").read().strip()
    print(f"基准：现代白话低分改写稿  {len(base)} 字\n")

    print("=== 噪声：同一段文字测 3 次 ===")
    noise = []
    for i in range(3):
        s = score(base)
        noise.append(s)
        print(f"  第{i + 1}次 {s:.4f}")
        time.sleep(1)
    lo, hi = min(noise), max(noise)
    print(f"  抖动范围 {lo:.4f} – {hi:.4f}（差 {hi - lo:.4f}）\n")

    variants = {
        "对照（中性段落）": f"{base}\n\n{CONTROL}",
        "ZQ2 通过X实现Y": f"{base}\n\n{ZQ2}",
        "ZQ1 指标+改善+数字": f"{base}\n\n{ZQ1}",
        "ZQ5 一是二是三是": f"{base}\n\n{ZQ5}",
        "DASH 破折号密集": base.replace("，", "——", 6),
    }

    print("=== 注入单个特征 ===")
    rows = [{"variant": "原始（3 次均值）", "score": round(sum(noise) / len(noise), 4)}]
    baseline = sum(noise) / len(noise)
    print(f"  {'原始（均值）':20s} {baseline:.4f}")
    for name, text in variants.items():
        s = score(text)
        rows.append({"variant": name, "score": s, "delta": round(s - baseline, 4), "chars": len(text)})
        print(f"  {name:20s} {s:.4f}  Δ{s - baseline:+.4f}  {len(text)} 字")

    out = ROOT / "data" / "exp_inject_round2.json"
    out.write_text(json.dumps({"base": "data/local_03.txt", "noise": noise, "rows": rows},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已存 {out}")


if __name__ == "__main__":
    main()