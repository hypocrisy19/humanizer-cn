# -*- coding: utf-8 -*-
"""对照实验：给人类水平文本注入单个"AI 特征"，看朱雀分数会不会跳。

被测假设（来自同类项目）：
  ZQ2  连续「通过X，实现Y」模板   —— humanize-cn 声称 AIGC≈0.99
  ZQ1  连续「指标+改善动词+数字」 —— humanize-cn 声称 AIGC≈0.95
  ZQ5  「一是/二是/三是」三段式    —— humanize-cn 声称高权重
  DASH 破折号密集                 —— novel-humanize / lieflat 声称必须清零
对照：同样长度、无任何模板的普通段落（排除"长度效应"）。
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


def score(text: str) -> tuple[float, int]:
    body = classify(text).get("body") or {}
    segs = body.get("segment_labels") or []
    return float(body.get("softmax_confidence") or 0), (segs[0]["label"] if segs else -1)


def read(path: str) -> str:
    return io.open(ROOT / path, encoding="utf-8").read().strip()


CONTROL = ("这段材料来自公开报道，时间跨度大约三个月。文中的几个案例分别发生在不同城市，"
           "细节上有些出入，受访者的说法也不完全一致。")

ZQ2 = ("通过优化审批流程，团队实现了交付周期的缩短。通过引入自动化工具，项目实现了人力成本的下降。"
       "通过建立反馈机制，产品实现了用户满意度的提升。")

ZQ1 = ("改造完成之后，产能提升了12%。上线三个月后，退货率降低了8%。"
       "试点期间，客单价增长了9%，复购率同比提升6%。")

ZQ5 = ("一是流程更顺畅，二是成本更可控，三是响应更及时。这三个方面互相支撑，共同构成了完整的能力体系。")


def main() -> None:
    candidates = {
        "朱自清《背影》": "eval/out/human_baseline.txt",
        "鲁迅《故乡》": "eval/out/human_baseline2.txt",
        "本地改写稿（03）": "data/local_03.txt",
        "本地改写稿（10）": "data/local_best.txt",
    }
    print("=== 第一步：给候选基准打分 ===")
    bases = {}
    for name, path in candidates.items():
        try:
            text = read(path)
        except OSError:
            print(f"  {name}: 文件缺失")
            continue
        s, label = score(text)
        bases[name] = (text, s, label)
        print(f"  {name:16s} {len(text):4d} 字  {s:.4f}  label={label}")

    if not bases:
        return
    base_name, (base, base_score, _) = min(bases.items(), key=lambda kv: kv[1][1])
    print(f"\n基准选用：{base_name}（{base_score:.4f}）\n")

    variants = {
        "对照（中性段落）": f"{base}\n\n{CONTROL}",
        "ZQ2 通过X实现Y": f"{base}\n\n{ZQ2}",
        "ZQ1 指标+改善+数字": f"{base}\n\n{ZQ1}",
        "ZQ5 一是二是三是": f"{base}\n\n{ZQ5}",
        "DASH 破折号密集": base.replace("，", "——", 6),
    }

    print("=== 第二步：注入单个特征，看分数变化 ===")
    rows = [{"variant": "原始", "score": base_score, "delta": 0.0, "chars": len(base)}]
    print(f"  {'原始':22s} {base_score:.4f}  {len(base)} 字")
    control_score = None
    for name, text in variants.items():
        s, label = score(text)
        if name.startswith("对照"):
            control_score = s
        delta = s - (control_score if control_score is not None and not name.startswith("对照")
                     else base_score)
        rows.append({"variant": name, "score": s, "delta": round(delta, 4), "chars": len(text)})
        print(f"  {name:22s} {s:.4f}  Δ{delta:+.4f}  {len(text)} 字")

    out = ROOT / "data" / "exp_inject_results.json"
    out.write_text(json.dumps({"base": base_name, "base_score": base_score, "rows": rows},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已存 {out}")


if __name__ == "__main__":
    main()