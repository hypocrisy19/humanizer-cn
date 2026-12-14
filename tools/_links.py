# -*- coding: utf-8 -*-
"""调试：打印页面里的链接（找文章入口用）。"""
import re
import sys

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}

for url in sys.argv[1:]:
    try:
        r = httpx.get(url, timeout=20, headers=UA, follow_redirects=True)
    except Exception as exc:
        print(url, "ERR", exc)
        continue
    links = re.findall(r'href="([^"]+)"', r.text)
    uniq = list(dict.fromkeys(links))
    print(f"\n== {url}  {r.status_code}  {len(r.text)} bytes  {len(uniq)} links")
    for link in uniq[:25]:
        print("  ", link[:110])