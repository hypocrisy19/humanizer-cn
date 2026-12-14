# -*- coding: utf-8 -*-
"""带进度、断点续传的下载器（GitHub 证书有问题时跳过校验）。

用法：python tools/download.py URL 输出路径
"""
from __future__ import annotations

import os
import sys
import time

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")


def human(n: float) -> str:
    return f"{n / 2**20:.0f} MB" if n < 2**30 else f"{n / 2**30:.2f} GB"


def download(url: str, dest: str, insecure: bool = True, retries: int = 30) -> None:
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    attempt = 0
    while attempt < retries:
        attempt += 1
        have = os.path.getsize(dest) if os.path.exists(dest) else 0
        headers = {"User-Agent": "Mozilla/5.0"}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            _once(url, dest, have, headers, insecure)
            return
        except Exception as exc:  # 对端断流、超时都会走到这里
            print(f"  第{attempt}次中断：{type(exc).__name__}，10 秒后续传…", flush=True)
            time.sleep(10)
    raise SystemExit(f"重试 {retries} 次仍未完成：{dest}")


def _once(url: str, dest: str, have: int, headers: dict, insecure: bool) -> None:
    start = time.time()
    with httpx.stream("GET", url, headers=headers, follow_redirects=True,
                      timeout=60, verify=not insecure) as r:
        if r.status_code == 416:
            print("已完成")
            return
        total = int(r.headers.get("content-length") or 0) + have
        mode = "ab" if have and r.status_code == 206 else "wb"
        if mode == "wb":
            have = 0
        done = have
        with open(dest, mode) as fh:
            last = 0.0
            for chunk in r.iter_bytes(1024 * 512):
                fh.write(chunk)
                done += len(chunk)
                now = time.time()
                if now - last > 30:
                    last = now
                    speed = (done - have) / max(now - start, 1e-6)
                    pct = done / total * 100 if total else 0
                    print(f"  {human(done)} / {human(total)}  {pct:5.1f}%  {speed / 2**20:.1f} MB/s",
                          flush=True)
    print(f"完成 {dest}  {human(os.path.getsize(dest))}")


if __name__ == "__main__":
    download(sys.argv[1], sys.argv[2])