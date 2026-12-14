# -*- coding: utf-8 -*-
"""抓同类项目的具体规则文本，供后续验证。"""
import re
from pathlib import Path

import httpx

H = {"User-Agent": "Mozilla/5.0"}
C = httpx.Client(timeout=30, verify=False, headers=H, follow_redirects=True)
OUT = Path("data/competitor")
OUT.mkdir(parents=True, exist_ok=True)

TARGETS = {
    "humanize-cn": ["weiyinerzui/humanize-cn", ["README.md", "detect.py"]],
    "anti-zhuque": ["qoqu/anti-zhuque", ["README.md"]],
    "novel-humanize": ["qi531416/novel-humanize", ["README.md"]],
    "lieflat": ["larashero3-dotcom/lieflat-less-ai-tone", ["README.md"]],
}

KEYS = ("朱雀", "维度", "破折号", "——", "触发", "指标", "规则", "分节", "小标题", "引号", "承接")

for name, (repo, files) in TARGETS.items():
    print("=" * 72)
    print(name, repo)
    for fname in files:
        text = ""
        for branch in ("main", "master"):
            try:
                r = C.get(f"https://raw.githubusercontent.com/{repo}/{branch}/{fname}")
                if r.status_code == 200:
                    text = r.text
                    break
            except Exception:
                pass
        if not text:
            print(f"  [{fname}] 抓不到")
            continue
        (OUT / f"{name}-{fname.replace('/', '_')}").write_text(text, encoding="utf-8")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        hits = [l for l in lines if any(k in l for k in KEYS)]
        print(f"  [{fname}] {len(text)} 字符，命中 {len(hits)} 行")
        for l in hits[:14]:
            print("    ", l[:150])