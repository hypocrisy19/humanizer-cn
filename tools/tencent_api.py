# -*- coding: utf-8 -*-
"""腾讯云 API 通用客户端（TC3-HMAC-SHA256 签名）。

用途：调用朱雀 AIGC 检测接口（等你在控制台拿到 Action / Version 后填进来）。

凭据放在 .secrets/tencent.json（已在 .gitignore 里）：
{
  "secret_id": "AKID...",
  "secret_key": "...",
  "region": "ap-guangzhou"
}

先自检（调用免费的 CVM DescribeRegions）：
    python tools/tencent_api.py ping
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import sys
import time
from pathlib import Path

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
SECRET_FILE = ROOT / ".secrets" / "tencent.json"


def load_secrets() -> dict:
    if not SECRET_FILE.exists():
        raise SystemExit(
            f"缺少凭据文件：{SECRET_FILE}\n"
            f"请写入 {{\"secret_id\": \"...\", \"secret_key\": \"...\", \"region\": \"ap-guangzhou\"}}"
        )
    data = json.loads(SECRET_FILE.read_text(encoding="utf-8"))
    for key in ("secret_id", "secret_key"):
        if not data.get(key):
            raise SystemExit(f"凭据文件缺少 {key}")
    data.setdefault("region", "ap-guangzhou")
    return data


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sign(secret_id: str, secret_key: str, host: str, service: str,
         action: str, version: str, region: str, payload: dict) -> tuple[dict, str]:
    timestamp = int(time.time())
    date = time.strftime("%Y-%m-%d", time.gmtime(timestamp))
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    content_type = "application/json; charset=utf-8"

    canonical_headers = (
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-tc-action:{action.lower()}\n"
    )
    signed_headers = "content-type;host;x-tc-action"
    hashed_payload = hashlib.sha256(body.encode("utf-8")).hexdigest()
    canonical_request = "\n".join([
        "POST", "/", "", canonical_headers, signed_headers, hashed_payload,
    ])

    credential_scope = f"{date}/{service}/tc3_request"
    string_to_sign = "\n".join([
        "TC3-HMAC-SHA256",
        str(timestamp),
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    secret_date = _hmac(("TC3" + secret_key).encode("utf-8"), date)
    secret_service = _hmac(secret_date, service)
    secret_signing = _hmac(secret_service, "tc3_request")
    signature = hmac.new(secret_signing, string_to_sign.encode("utf-8"),
                         hashlib.sha256).hexdigest()

    auth = (f"TC3-HMAC-SHA256 Credential={secret_id}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}")

    headers = {
        "Authorization": auth,
        "Content-Type": content_type,
        "Host": host,
        "X-TC-Action": action,
        "X-TC-Timestamp": str(timestamp),
        "X-TC-Version": version,
        "X-TC-Region": region,
    }
    return headers, body


def call(action: str, version: str, host: str, service: str,
         payload: dict, region: str | None = None) -> dict:
    sec = load_secrets()
    headers, body = sign(sec["secret_id"], sec["secret_key"], host, service,
                         action, version, region or sec["region"], payload)
    resp = httpx.post(f"https://{host}/", headers=headers, content=body.encode("utf-8"),
                      timeout=30)
    data = resp.json()
    if "Response" in data and "Error" in data["Response"]:
        err = data["Response"]["Error"]
        raise RuntimeError(f"{err.get('Code')}: {err.get('Message')}")
    return data


def cmd_ping() -> None:
    data = call("DescribeRegions", "2017-03-12", "cvm.tencentcloudapi.com", "cvm",
                {"Limit": 1}, region="ap-guangzhou")
    total = data.get("Response", {}).get("TotalCount")
    print(f"签名正常，CVM 返回地区数 {total}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    if sys.argv[1] == "ping":
        cmd_ping()
        return
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    body = json.loads(Path(cfg["payload_file"]).read_text(encoding="utf-8"))
    out = call(cfg["action"], cfg["version"], cfg["host"], cfg["service"], body,
               cfg.get("region"))
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()