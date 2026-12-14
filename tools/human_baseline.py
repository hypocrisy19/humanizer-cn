# -*- coding: utf-8 -*-
"""抓真人写的网页正文，用朱雀打分，做"现代真人"基线。

用法：
    python tools/human_baseline.py --list https://sspai.com/
    python tools/human_baseline.py --score https://sspai.com/post/xxxxx 600
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def fetch(url: str) -> str:
    r = httpx.get(url, timeout=20, follow_redirects=True,
                  headers={"User-Agent": UA})
    r.raise_for_status()
    return r.text


def to_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?i)<br\s*/?>", "\n", page)
    page = re.sub(r"(?i)</p>", "\n\n", page)
    page = re.sub(r"<[^>]+>", "", page)
    page = html.unescape(page)
    page = re.sub(r"[ \t\u3000]+", " ", page)
    lines = [ln.strip() for ln in page.splitlines()]
    paras = [ln for ln in lines if len(ln) >= 40]
    return "\n\n".join(paras)


def pick_chunk(text: str, target: int = 600) -> str:
    out, size = [], 0
    for para in text.split("\n\n"):
        if size >= target:
            break
        out.append(para)
        size += len(para)
    return "\n\n".join(out)


def cmd_list(url: str) -> None:
    page = fetch(url)
    links = re.findall(r'href="(https?://[^"]+|/[^"]{3,})"', page)
    seen, count = set(), 0
    for link in links:
        if not re.search(r"(post|article|p/|/a/)\d+", link):
            continue
        full = link if link.startswith("http") else url.rstrip("/") + link
        if full in seen:
            continue
        seen.add(full)
        print(full)
        count += 1
        if count >= 12:
            break


def cmd_score(url: str, size: int) -> None:
    text = pick_chunk(to_text(fetch(url)), size)
    print(f"来源 {url}\n字数 {len(text)}\n{'-' * 40}\n{text[:300]}...\n{'-' * 40}")
    r = classify(text)
    body = r.get("body") or {}
    print(f"AI 概率 {body.get('softmax_confidence')}  "
          f"label {[s['label'] for s in body.get('segment_labels', [])]}  "
          f"labels_ratio {body.get('labels_ratio')}")


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    if args[0] == "--list":
        cmd_list(args[1])
    elif args[0] == "--score":
        cmd_score(args[1], int(args[2]) if len(args) > 2 else 600)
    else:
        cmd_score(args[0], int(args[1]) if len(args) > 1 else 600)


if __name__ == "__main__":
    main()