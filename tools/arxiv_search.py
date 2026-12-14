# -*- coding: utf-8 -*-
"""抓 arXiv 搜索结果页（HTML），列出标题与链接。

用法：python tools/arxiv_search.py "humanizing machine-generated text"
"""
from __future__ import annotations

import html
import re
import sys
import urllib.parse

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}


def clean(s: str) -> str:
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    query = " ".join(sys.argv[1:]) or "humanizing machine-generated text"
    url = "https://arxiv.org/search/?query=" + urllib.parse.quote(query) + "&searchtype=all"
    r = httpx.get(url, timeout=40, headers=UA, follow_redirects=True)
    page = r.text
    items = re.findall(r'<li class="arxiv-result">(.*?)</li>', page, flags=re.S)
    print(f"# {query} → {len(items)} 条\n")
    for block in items[:8]:
        title = re.search(r'<p class="title is-5 mathjax">(.*?)</p>', block, flags=re.S)
        link = re.search(r'href="(https://arxiv.org/abs/[^"]+)"', block)
        abst = re.search(r'<span class="abstract-full has-text-grey-dark mathjax">(.*?)</span>', block, flags=re.S)
        print("##", clean(title.group(1)) if title else "?")
        print("  ", link.group(1) if link else "")
        if abst:
            print("  ", clean(abst.group(1))[:400])
        print()


if __name__ == "__main__":
    main()