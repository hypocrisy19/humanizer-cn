# -*- coding: utf-8 -*-
"""对已启动的服务跑三种引擎的真实对比。用法：python tools/try_llm.py [文本文件]"""
import io
import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8848"
TEXT_FILE = sys.argv[1] if len(sys.argv) > 1 else "data/sample_ai.txt"


def run(engine: str, strength: float) -> dict:
    with httpx.Client(base_url=BASE, timeout=300) as c:
        resp = c.post("/api/rewrite", json={"text": text, "engine": engine, "strength": strength})
        resp.raise_for_status()
        return resp.json()


text = io.open(TEXT_FILE, encoding="utf-8").read().strip()
print(f"原文 {len(text)} 字\n")

results = {}
for engine, strength in (("rule", 0.75), ("llm", 0.6), ("hybrid", 0.65)):
    print(f"--- {engine} 运行中 ...", flush=True)
    res = run(engine, strength)
    results[engine] = res
    print(f"{engine}: {res['before']['score']} → {res['after']['score']} "
          f"({res['elapsed_ms']}ms, engine={res['engine']})")
    print("  notes:", res.get("notes"))
    print("  规则:", "；".join(res.get("applied_labels") or []) or "—")
    print("  输出:\n" + res["text"] + "\n")

out = {"text": text, "results": {k: {"score": [v["before"]["score"], v["after"]["score"]],
                                     "elapsed_ms": v["elapsed_ms"], "text": v["text"],
                                     "notes": v.get("notes"), "applied": v.get("applied_labels")}
                                 for k, v in results.items()}}
io.open("data/last_llm_compare.json", "w", encoding="utf-8").write(
    json.dumps(out, ensure_ascii=False, indent=2))
print("已保存 data/last_llm_compare.json")