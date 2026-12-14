# -*- coding: utf-8 -*-
"""汇总朱雀检测结果，输出对照表。"""
import io
import json
import sys
from collections import defaultdict

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

PATH = "tools/.zhuque_results.json"
rows = json.loads(io.open(PATH, encoding="utf-8").read())

AI_HINTS = ("未发现明显的人工创作特征", "人工创作特征较弱", "疑似AI", "AI生成")
HUMAN_HINTS = ("人工创作特征明显", "人工创作特征较强")


def judge(verdict: str) -> str:
    v = (verdict or "").replace("\n", " ")
    if any(h in v for h in AI_HINTS):
        return "AI"
    if any(h in v for h in HUMAN_HINTS):
        return "人"
    return "?"


def seg_ratio(segs):
    total = sum(s.get("len", 0) for s in segs) or 1
    red = sum(s.get("len", 0) for s in segs if s.get("cls") == "danger")
    return round(red / total * 100)


merged = defaultdict(dict)
for r in rows:
    if r.get("id") and r.get("kind"):
        merged[r["id"]][r["kind"]] = r
    elif r.get("id"):
        merged[r["id"]].setdefault("C", r)

print("| # | 原文 A | 改写 C | 说明 |")
print("| --- | --- | --- | --- |")
stat = {"A": {"AI": 0, "人": 0, "?": 0}, "C": {"AI": 0, "人": 0, "?": 0}}
for i in sorted(merged):
    a = merged[i].get("A", {})
    c = merged[i].get("C", {})
    ja = judge(a.get("verdict", "")) if a else "-"
    jc = judge(c.get("verdict", "")) if c else "-"
    if ja in stat["A"]:
        stat["A"][ja] += 1
    if jc in stat["C"]:
        stat["C"][jc] += 1
    red_a = seg_ratio(a.get("segs", [])) if a.get("segs") else "-"
    red_c = seg_ratio(c.get("segs", [])) if c.get("segs") else "-"
    err = a.get("error") or c.get("error") or ""
    print(f"| {i} | {ja}（红区 {red_a}%） | {jc}（红区 {red_c}%） | {err} |")

print()
print("原文 A：", stat["A"])
print("改写 C：", stat["C"])
if stat["C"]["人"] + stat["C"]["AI"]:
    n = stat["C"]["人"] + stat["C"]["AI"]
    print(f"\n改写后通过率：{stat['C']['人']}/{n} = {stat['C']['人'] / n * 100:.0f}%")