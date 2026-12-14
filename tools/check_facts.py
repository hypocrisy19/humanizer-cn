# -*- coding: utf-8 -*-
"""验证大模型改写的事实保真与白名单。"""
import re
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8848"
TEXT = (
    "据中国互联网络信息中心统计，截至2024年12月，我国短视频用户规模达到10.4亿，"
    "较2023年增长约3.2%。首先，短视频极大地降低了内容创作门槛。"
    "其次，它为平台带来了可观的广告收入，2024年市场规模突破3800亿元。"
    "值得注意的是，用户日均使用时长达151分钟，同比增长12%。"
    "综上所述，短视频既是机遇也是挑战。"
)
NUMBERS = re.findall(r"\d+(?:\.\d+)?%?", TEXT)

with httpx.Client(base_url=BASE, timeout=300) as c:
    # 1. 事实保真
    res = c.post("/api/rewrite", json={"text": TEXT, "engine": "llm", "strength": 0.6}).json()
    out = res["text"]
    print(f"评分 {res['before']['score']} → {res['after']['score']}，{res['elapsed_ms']}ms\n")
    print("输出:\n" + out + "\n")

    missing = [n for n in NUMBERS if n not in out]
    print(f"原文数字 {NUMBERS}")
    print(f"缺失: {missing or '无'}")

    # 2. 白名单（大模型引擎）
    c.put("/api/config", json={"whitelist": ["短视频用户规模", "算法推荐"]})
    res2 = c.post("/api/rewrite", json={
        "text": "首先，算法推荐极大提升了分发效率，短视频用户规模持续扩大。其次，平台生态日益完善。",
        "engine": "llm",
        "strength": 0.6,
    }).json()
    print("\n白名单测试输出:\n" + res2["text"])
    kept = "短视频用户规模" in res2["text"]
    print(f"白名单词保留: {kept}")
    c.put("/api/config", json={"whitelist": []})