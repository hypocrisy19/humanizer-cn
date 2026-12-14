# -*- coding: utf-8 -*-
"""朱雀文本分类（EdgeOne AI Gateway）客户端。

用法：
    python tools/zhuque_gw.py ping                       # 连通性/鉴权自检
    python tools/zhuque_gw.py text "要检测的文本"
    python tools/zhuque_gw.py file eval/out/01_C.txt

凭据来源（优先级从高到低）：
1. 环境变量 MAKERS_MODELS_KEY
2. .secrets/edgeone.json  {"api_key": "..."}
"""
from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
URL = "https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify"
KEY_FILE = ROOT / ".secrets" / "edgeone.json"


def get_key() -> str:
    for name in ("MAKERS_AIG_KEY", "MAKERS_MODELS_KEY"):
        key = os.getenv(name, "").strip()
        if key:
            return key
    if KEY_FILE.exists():
        try:
            data = json.loads(KEY_FILE.read_text(encoding="utf-8"))
            key = (data.get("api_key") or data.get("key") or "").strip()
        except (OSError, json.JSONDecodeError):
            key = ""
    if not key:
        raise SystemExit(
            f"缺少 API Key。请二选一：\n"
            f"  1) 在 {KEY_FILE} 写入 {{\"api_key\": \"...\"}}\n"
            f"  2) 设置环境变量 MAKERS_AIG_KEY"
        )
    return key


def classify(text: str, is_merge: bool = True, timeout: float = 120) -> dict:
    headers = {
        "Authorization": f"Bearer {get_key()}",
        "Content-Type": "application/json",
    }
    payload = {"text": text, "is_merge": is_merge}
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(URL, headers=headers, json=payload)
    try:
        body = resp.json()
    except ValueError:
        body = {"raw": resp.text[:500]}
    return {"status": resp.status_code, "body": body}


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return

    if args[0] == "ping":
        headers = {"Authorization": f"Bearer {get_key()}", "Content-Type": "application/json"}
        with httpx.Client(timeout=60) as client:
            resp = client.post(URL, headers=headers, json={"text": "你好，世界。", "is_merge": True})
        print(f"HTTP {resp.status_code}")
        print(resp.text[:800])
        return

    if args[0] == "file":
        text = io.open(args[1], encoding="utf-8").read()
    elif args[0] == "text":
        text = args[1]
    else:
        text = " ".join(args)

    out = classify(text)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()