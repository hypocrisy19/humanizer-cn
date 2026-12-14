# -*- coding: utf-8 -*-
"""在 HF 镜像 / 魔搭上搜现成的「人味化 / 降AI」模型。

用法：python tools/find_humanizer.py
"""
from __future__ import annotations

import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}

HF = "https://hf-mirror.com/api/models"
QUERIES = ["humanize", "humanizer", "de-ai", "aigc-text", "ai-text-detector-paraphrase",
           "降AI", "humanlike", "paraphrase-ai"]

seen = set()
for q in QUERIES:
    try:
        r = httpx.get(HF, params={"search": q, "limit": 12, "sort": "downloads",
                                  "direction": -1}, timeout=20, headers=UA)
        items = r.json()
    except Exception as exc:
        print(f"[{q}] 失败 {exc}")
        continue
    if not items:
        continue
    print(f"\n## {q}（{len(items)} 条）")
    for m in items:
        mid = m.get("modelId") or m.get("id")
        if mid in seen or not mid:
            continue
        seen.add(mid)
        print(f"  {mid:<58} ↓{m.get('downloads', 0):<8} ♥{m.get('likes', 0)}")