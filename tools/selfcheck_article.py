# -*- coding: utf-8 -*-
"""自检：把刚写的文章送进自家分析器和朱雀。"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app.analyzer import analyze  # noqa: E402
from zhuque_gw import classify  # noqa: E402

text = io.open(sys.argv[1] if len(sys.argv) > 1
               else ROOT / "docs/文章-删掉10处套话朱雀分数没动.md", encoding="utf-8").read()
# 去掉标题、表格、代码块，只留正文段落（朱雀看正文更公平）
body = "\n\n".join(
    p.strip() for p in text.split("\n\n")
    if p.strip() and not p.strip().startswith(("#", "|", "```", ">", "*", "-", "`"))
)
print(f"全文 {len(text)} 字，正文 {len(body)} 字")

a = analyze(body)
print(f"自研 AI 味指数：{a['score']}（{a['level']['label']}）")

r = classify(body).get("body") or {}
print(f"朱雀 AI 概率：{r.get('softmax_confidence')}")
segs = r.get("segment_labels") or []
print(f"判定：label={segs[0]['label'] if segs else '?'}  分段数={len(segs)}")

top = sorted(a["features"], key=lambda f: -f["score"])[:5]
for f in top:
    print(f"  {f['label']}: {f['score']}")