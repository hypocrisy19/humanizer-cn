# -*- coding: utf-8 -*-
"""反向实验：从 AI 稿里删特征；再往低分稿里高密度加特征。

方向 1（删）：10_A 原文 0.9999，去掉全部连接词套话（首先/其次/此外/值得注意的是/综上所述/因此/与此同时）
方向 2（加）：本地低分稿 0.0104，加一段"通过…实现…——数字"的高密度模板
对照：加一段同样长度的中性文字
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402


def score(text: str) -> float:
    body = classify(text).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


AI_TEXT = io.open(ROOT / "eval/out/10_A.txt", encoding="utf-8").read().strip()
LOW_TEXT = io.open(ROOT / "data/local_best.txt", encoding="utf-8").read().strip()

# 方向 1：删掉所有连接词套话
STRIP_RULES = [
    ("首先，", ""), ("其次，", ""), ("此外，", ""), ("值得注意的是，", ""),
    ("综上所述，", ""), ("因此，", ""), ("与此同时，", ""),
]
stripped = AI_TEXT
removed = 0
for old, new in STRIP_RULES:
    removed += stripped.count(old)
    stripped = stripped.replace(old, new)

NEUTRAL = ("这段材料来自公开报道，时间跨度大约三个月。文中的几个案例分别发生在不同城市，"
           "细节上有些出入，受访者的说法也不完全一致。")

SATURATED = ("通过重构审批链路，实现了响应速度的提升——从三天压到半天；通过引入智能调度，"
             "实现了人力的优化配置——同样的活少用两成人；通过建立闭环反馈，实现了满意度的"
             "持续改善——回访分数从七十八涨到九十一。")


def main() -> None:
    print("=== 方向 1：从 AI 稿里删连接词 ===")
    base_ai = score(AI_TEXT)
    strip = score(stripped)
    print(f"  原文            {base_ai:.4f}  {len(AI_TEXT)} 字")
    print(f"  删掉{removed}处套话 {strip:.4f}  Δ{strip - base_ai:+.4f}  {len(stripped)} 字")

    print("\n=== 方向 2：往低分稿里高密度加特征 ===")
    base_low = score(LOW_TEXT)
    control = score(f"{LOW_TEXT}\n\n{NEUTRAL}")
    saturated = score(f"{LOW_TEXT}\n\n{SATURATED}")
    print(f"  原文            {base_low:.4f}  {len(LOW_TEXT)} 字")
    print(f"  加中性段（对照）  {control:.4f}  Δ{control - base_low:+.4f}")
    print(f"  加高密度模板段    {saturated:.4f}  Δ{saturated - control:+.4f}（相对对照）")

    out = ROOT / "data" / "exp_ablate_results.json"
    out.write_text(json.dumps({
        "ai": {"original": base_ai, "stripped": strip, "removed_connectives": removed,
               "chars": [len(AI_TEXT), len(stripped)]},
        "low": {"original": base_low, "control": control, "saturated": saturated},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已存 {out}")


if __name__ == "__main__":
    main()