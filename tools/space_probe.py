# -*- coding: utf-8 -*-
"""探测 HF Space 是否可用（含 Gradio 接口）。"""
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0"}
URLS = [
    "https://hf-mirror.com/api/spaces/jialinyyzz/humanizer",
    "https://jialinyyzz-humanizer.hf.space/",
    "https://jialinyyzz-humanizer.hf.space/config",
    "https://huggingface.co/api/spaces/jialinyyzz/humanizer",
]
for u in URLS:
    try:
        r = httpx.get(u, timeout=20, headers=UA, follow_redirects=True)
        body = r.text[:200].replace("\n", " ")
        print(f"{u}\n  {r.status_code}  len={len(r.text)}  {body}\n")
    except Exception as exc:
        print(f"{u}\n  ERR {type(exc).__name__}: {str(exc)[:80]}\n")