# -*- coding: utf-8 -*-
"""Bing 搜索（抓 HTML），用于查资料。

用法：python tools/websearch.py "查询词" [结果数]
"""
from __future__ import annotations

import html
import re
import sys
import urllib.parse

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def search(query: str, limit: int = 8) -> list[dict]:
    url = "https://www.bing.com/search?q=" + urllib.parse.quote(query) + "&count=20"
    r = httpx.get(url, headers=UA, timeout=20, follow_redirects=True)
    page = r.text

    items = []
    for block in re.findall(r'<li class="b_algo".*?</li>', page, flags=re.S):
        m = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, flags=re.S)
        if not m:
            continue
        link, title = m.group(1), strip_tags(m.group(2))
        snippet = ""
        sm = re.search(r"<p[^>]*>(.*?)</p>", block, flags=re.S)
        if sm:
            snippet = strip_tags(sm.group(1))
        items.append({"title": title, "url": link, "snippet": snippet[:220]})
        if len(items) >= limit:
            break
    return items


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    query = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    results = search(query, limit)
    print(f"# {query}（{len(results)} 条）\n")
    for i, item in enumerate(results, 1):
        print(f"{i}. {item['title']}")
        print(f"   {item['url']}")
        if item["snippet"]:
            print(f"   {item['snippet']}")
        print()


if __name__ == "__main__":
    main()