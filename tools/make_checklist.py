# -*- coding: utf-8 -*-
"""生成手工检测清单：eval/待测清单.md"""
import io
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "eval" / "待测清单.md"
TITLES = {
    "03": "人工智能会抢走工作吗（科技）",
    "04": "新能源汽车的下半场（科技）",
    "05": "孩子要不要学编程（教育）",
    "06": "双减之后的家庭教育（教育）",
    "07": "成年人的社交疲惫（情感）",
    "08": "异地恋如何维系（情感）",
    "09": "短视频与注意力（时评）",
    "10": "城市烟火气（时评）",
}
KIND = {"A": "原文（AI 直出）", "C": "改写（混合 0.65）"}

lines = [
    "# 朱雀待测清单（03–10）",
    "",
    "> 共 16 篇。每测一篇消耗 1 次额度，当前约剩 17 次。",
    "",
    "## 怎么用",
    "",
    "1. 打开朱雀：<https://matrix.tencent.com/ai-detect/>",
    "2. 点「清空」→ 粘贴下面某一段 → 点「立即检测」→ 拖滑块",
    "3. 等结果，把**判定原话**填到文末表格里（例如「未发现明显的人工创作特征」）",
    "4. 如果分段有颜色，顺手记一下大概比例（全红 / 部分红 / 绿）",
    "",
    "> 注意：每篇都必须 >350 字，下面的文本都已经满足，**整段复制，别删段落**。",
    "",
    "---",
    "",
]

index = 1
for sid in sorted(TITLES):
    for kind in ("A", "C"):
        path = ROOT / "eval" / "out" / f"{sid}_{kind}.txt"
        text = path.read_text(encoding="utf-8").strip()
        lines += [
            f"## {index:02d}. {sid} · {TITLES[sid]} · {KIND[kind]}",
            "",
            f"字数：{len(text)}",
            "",
            "```text",
            text,
            "```",
            "",
        ]
        index += 1

lines += [
    "---",
    "",
    "## 记录表",
    "",
    "| # | 稿子 | 字数 | 朱雀判定（粘贴原话） | 红区比例 |",
    "| --- | --- | --- | --- | --- |",
]
index = 1
for sid in sorted(TITLES):
    for kind in ("A", "C"):
        text = (ROOT / "eval" / "out" / f"{sid}_{kind}.txt").read_text(encoding="utf-8").strip()
        lines.append(f"| {index:02d} | {sid}_{kind} | {len(text)} |  |  |")
        index += 1

lines += ["", "判定填完发我，我按 5 对数据出结论。", ""]

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"已生成 {OUT}（{index - 1} 篇）")