"""改写结果的质检工具：事实核对 + 风格提示。

CLI（tools/run_article.py）和网页接口共用这一份逻辑。
"""

from __future__ import annotations

import re
from collections import Counter

# 不能丢的东西：数字（含单位）、日期、引号内原话
PROTECTED = re.compile(
    r"\d+(?:\.\d+)?(?:%|％|亿|万|千|元|块|年|月|日|岁|人|次|分钟|小时)?"
    r"|[“\"「『][^”\"」』]{2,40}[”\"」』]"
)

LIST_RE = re.compile(r"^\s*(?:[1-9][、，.）)]|[一二三四五六七八九十][、，.）)])", re.M)
# 实测（tools/exp_inject2.py）里唯一能把朱雀分数往上推的模板句式
ENUM_RE = re.compile(r"一是.{0,50}?二是|首先.{0,60}?其次.{0,60}?最后")


def fact_tokens(text: str) -> Counter:
    return Counter(t.strip() for t in PROTECTED.findall(text or "") if len(t.strip()) >= 2)


def missing_facts(original: str, candidate: str) -> list[str]:
    """候选稿里丢掉了原文中的哪些数字/引语。"""
    need = fact_tokens(original)
    have = fact_tokens(candidate)
    return [tok for tok, n in need.items() if have.get(tok, 0) < n]


# 否定词：改写里丢掉一个「不」，意思就反了，但数字/引号检查看不出来
NEG_CHARS = "不没未无非勿"


def negation_count(text: str) -> int:
    return sum((text or "").count(c) for c in NEG_CHARS)


def negation_drift(original: str, candidate: str) -> dict | None:
    """候选稿是否比原文少了否定词。返回 None 表示没少。"""
    before, after = negation_count(original), negation_count(candidate)
    if after < before:
        return {"before": before, "after": after, "drop": before - after}
    return None


def style_flags(text: str) -> list[str]:
    """粗糙但有效的可读性信号。"""
    flags: list[str] = []
    if LIST_RE.search(text):
        flags.append("编号列表体")
    if ENUM_RE.search(text):
        flags.append("三段式枚举")
    sents = [s for s in re.split(r"[。！？\n]", text) if len(s.strip()) > 1]
    if sents:
        avg = sum(len(s) for s in sents) / len(sents)
        if avg < 12:
            flags.append(f"句子过碎（均值{avg:.0f}字）")
        elif avg > 55:
            flags.append(f"句子过长（均值{avg:.0f}字）")
    paras = [p for p in text.split("\n\n") if p.strip()]
    if len(paras) < 3:
        flags.append("段落过少")
    return flags


def preview(text: str, n: int = 60) -> str:
    return (text or "").replace("\n", " ")[:n] + "…"