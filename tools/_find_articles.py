# -*- coding: utf-8 -*-
"""从页面里挑出文章链接（/articles/123、/post/123、/a/xxxxx）。"""
import re
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}
url = sys.argv[1]
r = httpx.get(url, timeout=20, headers=UA, follow_redirects=True)
text = r.text
patterns = [r"/articles/\d+", r"/post/\d+", r"/a/[A-Za-z0-9]{5,}", r"/news/\d+",
            r"/n1/\d{4}/\d{4}/[^\"'\s]+\.html", r"/opinion/[^\"'\s]+\.html"]
found = []
for pat in patterns:
    for m in re.findall(pat, text):
        if m not in found:
            found.append(m)
print(f"{url} -> {len(found)} 条")
for link in found[:15]:
    print("  ", link)