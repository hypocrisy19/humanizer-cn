# -*- coding: utf-8 -*-
"""调用 HF Space 上的 humanizer 改写接口。

用法：python tools/space_call.py "要改写的文本"
"""
from __future__ import annotations

import json
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SPACE = "https://jialinyyzz-humanizer.hf.space"
UA = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}


def call(api: str, data: list, timeout: float = 600, space: str | None = None) -> list:
    base = space or SPACE
    with httpx.Client(timeout=timeout, headers=UA, follow_redirects=True) as c:
        r = c.post(f"{base}/gradio_api/call/{api}", json={"data": data})
        r.raise_for_status()
        event_id = r.json()["event_id"]
        out = c.get(f"{base}/gradio_api/call/{api}/{event_id}")
        out.raise_for_status()
        for line in out.text.splitlines():
            if line.startswith("data: "):
                payload = json.loads(line[6:])
                if isinstance(payload, list):
                    return payload
        return []


def main() -> None:
    text = sys.argv[1] if len(sys.argv) > 1 else "在当今社会，人工智能正在快速发展。"
    print("调用 humanize …")
    try:
        res = call("humanize", [text])
        print("humanize 返回：", json.dumps(res, ensure_ascii=False)[:600])
    except Exception as exc:
        print("humanize 失败：", type(exc).__name__, str(exc)[:200])

    print("\n调用 rewrite …")
    try:
        res = call("rewrite", [text, "[]"])
        html = res[0] if res else ""
        print("rewrite 返回长度", len(html))
        print(html[:600])
    except Exception as exc:
        print("rewrite 失败：", type(exc).__name__, str(exc)[:200])


if __name__ == "__main__":
    main()