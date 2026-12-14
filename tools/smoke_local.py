# -*- coding: utf-8 -*-
"""冒烟：调用 /api/local/stream，打印流式事件。"""
import io
import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

text = io.open(sys.argv[1], encoding="utf-8").read().strip() if len(sys.argv) > 1 else (
    "远程办公这几年铺开得很快。它降低了通勤成本，也让企业的租金压力小了不少。"
    "不过沟通效率和团队氛围确实会受影响，所以很多公司开始转向混合办公。"
)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 1

with httpx.Client(timeout=600, trust_env=False) as c:
    with c.stream("POST", "http://127.0.0.1:8848/api/local/stream",
                  json={"text": text, "n": n}) as r:
        print("HTTP", r.status_code)
        for line in r.iter_lines():
            if line.startswith("data: "):
                evt = json.loads(line[6:])
                if evt.get("type") == "candidate":
                    print(f"  #{evt['index']} score={evt['score']} label={evt['label']} "
                          f"{evt['chars']}字 {evt['seconds']}s flags={evt['flags']} "
                          f"missing={evt['missing']}")
                    print("    " + evt["text"][:80].replace("\n", " "))
                else:
                    print(" ", evt)