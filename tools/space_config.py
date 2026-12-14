# -*- coding: utf-8 -*-
"""读取 HF Space 的 Gradio 配置，列出可用 API。"""
import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SPACE = sys.argv[1] if len(sys.argv) > 1 else "https://jialinyyzz-humanizer.hf.space"
cfg = httpx.get(f"{SPACE}/config", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).json()

print("app_id", cfg.get("app_id"), "| api_prefix", cfg.get("api_prefix"))
deps = cfg.get("dependencies", [])
print("dependencies:", len(deps))
for d in deps:
    api = d.get("api_name")
    if not api:
        continue
    print(f"  api_name={api:<24} inputs={d.get('inputs')} outputs={d.get('outputs')} queue={d.get('queue')}")

print("\ncomponents:")
for c in cfg.get("components", [])[:40]:
    props = c.get("props", {})
    label = props.get("label") or props.get("value") or ""
    print(f"  id={c.get('id'):<4} type={c.get('type'):<12} label={str(label)[:40]!r}")