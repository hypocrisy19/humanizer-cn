# -*- coding: utf-8 -*-
"""打印 Space 里关键组件的完整属性，搞清入参格式。"""
import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SPACE = "https://jialinyyzz-humanizer.hf.space"
cfg = httpx.get(f"{SPACE}/config", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).json()
by_id = {c["id"]: c for c in cfg.get("components", [])}

for cid in (5, 7, 13, 17, 18):
    c = by_id.get(cid, {})
    props = c.get("props", {})
    keep = {k: props[k] for k in ("label", "value", "placeholder", "lines", "show_label",
                                  "language", "wrap", "rtl", "visible", "elem_id")
            if k in props}
    print(f"--- id={cid} type={c.get('type')}")
    print(json.dumps(keep, ensure_ascii=False)[:800])
    print()