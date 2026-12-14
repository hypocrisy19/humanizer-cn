# -*- coding: utf-8 -*-
"""抓 arXiv 摘要页（HTML），输出标题与摘要。

用法：python tools/arxiv_fetch.py 2303.13408 2306.11698 ...
"""
from __future__ import annotations

import html
import re
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}


def clean(s: str) -> str:
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch(pid: str) -> None:
    url = f"https://arxiv.org/abs/{pid}"
    try:
        resp = httpx.get(url, timeout=30, headers=UA, follow_redirects=True)
    except httpx.HTTPError as exc:
        print(f"{pid}: 请求失败 {exc}")
        return
    page = resp.text
    title = re.search(r'<h1 class="title mathjax">(.*?)</h1>', page, re.S)
    abstract = re.search(r'<blockquote class="abstract mathjax">(.*?)</blockquote>', page, re.S)
    date = re.search(r'<div class="dateline">(.*?)</div>', page, re.S)
    print(f"## {clean(title.group(1)) if title else pid}")
    print(f"   https://arxiv.org/abs/{pid}")
    if date:
        print(f"   {clean(date.group(1))[:80]}")
    print(f"   {clean(abstract.group(1))[:900] if abstract else '(摘要未抓到)'}")
    print()


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        fetch(arg)