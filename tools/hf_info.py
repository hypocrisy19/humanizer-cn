# -*- coding: utf-8 -*-
"""看 HF 上某个模型的卡片与文件。用法：python tools/hf_info.py jialinyyzz/humanizer"""
from __future__ import annotations

import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0"}
MID = sys.argv[1] if len(sys.argv) > 1 else "jialinyyzz/humanizer"

card = httpx.get(f"https://hf-mirror.com/{MID}/raw/main/README.md", timeout=20, headers=UA)
print("=== README（前 2500 字）")
print(card.text[:2500] if card.status_code == 200 else f"读取失败 {card.status_code}")

info = httpx.get(f"https://hf-mirror.com/api/models/{MID}", timeout=20, headers=UA)
if info.status_code == 200:
    data = info.json()
    print("\n=== 文件")
    for s in data.get("siblings", [])[:30]:
        print("  ", s.get("rfilename"))
    print("\n=== 标签", data.get("tags", [])[:15])