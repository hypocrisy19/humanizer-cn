# -*- coding: utf-8 -*-
"""arXiv 检索：按关键词或 ID 拉论文标题+摘要。

用法：
    python tools/arxiv.py query "humanizing AI-generated text"
    python tools/arxiv.py ids 2303.13408 2306.11698
"""
from __future__ import annotations

import re
import sys
import urllib.parse

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

API = "http://export.arxiv.org/api/query"
UA = {"User-Agent": "humanizer-research/1.0"}


def _clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def parse(xml: str) -> list[dict]:
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", xml, flags=re.S):
        title = _clean(re.search(r"<title>(.*?)</title>", entry, flags=re.S).group(1))
        abstract = _clean(re.search(r"<summary>(.*?)</summary>", entry, flags=re.S).group(1))
        link = re.search(r"<id>(.*?)</id>", entry).group(1)
        pub = re.search(r"<published>(.*?)</published>", entry).group(1)[:10]
        out.append({"title": title, "abstract": abstract, "id": link, "published": pub})
    return out


def query(q: str, n: int = 5) -> list[dict]:
    url = f"{API}?search_query={urllib.parse.quote(q)}&start=0&max_results={n}&sortBy=relevance"
    r = httpx.get(url, headers=UA, timeout=30)
    return parse(r.text)


def by_ids(ids: list[str]) -> list[dict]:
    url = f"{API}?id_list={','.join(ids)}&max_results={len(ids)}"
    r = httpx.get(url, headers=UA, timeout=30)
    return parse(r.text)


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    if args[0] == "ids":
        items = by_ids(args[1:])
    elif args[0] == "query":
        items = query(" ".join(args[1:]))
    else:
        items = query(" ".join(args))

    for it in items:
        print(f"## {it['title']}  [{it['published']}]")
        print(it["id"])
        print(it["abstract"][:900])
        print()


if __name__ == "__main__":
    main()