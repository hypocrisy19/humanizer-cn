"""AI 味分析器：给中文文本打一个人味/AI 味分。

设计原则
--------
1. 只看可解释的表面特征，不做任何外部调用，纯离线、毫秒级；
2. 每个特征输出 0~1 的「AI 倾向分」和可读的证据片段，方便用户自己判断；
3. 权重之和为 1，总分 = 加权和 × 100。

注意：这里算的是「AI 腔」代理指标，不等于任何商业检测器（如朱雀）的判定结果。
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 基础工具


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def per100(count: int, n: int) -> float:
    return count * 100.0 / max(n, 1)


SENT_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]*")
CN_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_RE.findall(text) if s.strip()]


def split_paragraphs(text: str) -> list[str]:
    if re.search(r"\n\s*\n", text):
        parts = re.split(r"\n\s*\n", text)
    else:
        parts = text.split("\n")
    return [p.strip() for p in parts if p.strip()]


def snippet(text: str, m: re.Match, span: int = 14) -> str:
    s, e = m.start(), m.end()
    left = max(0, s - span)
    right = min(len(text), e + span)
    frag = text[left:right].replace("\n", " ")
    return ("…" if left > 0 else "") + frag + ("…" if right < len(text) else "")


# ---------------------------------------------------------------- 词表

# 典型的「作文式」过渡词：出现在句首/段首时最像 AI
HARD_CONNECTIVES = [
    "首先", "其次", "再次", "最后", "此外", "另外", "与此同时", "换句话说", "换言之",
    "简而言之", "总而言之", "综上所述", "总的来说", "值得注意的是", "需要注意的是",
    "值得一提的是", "由此可见", "基于此", "在此基础之上", "一方面", "另一方面",
    "不仅如此", "更重要的是", "总之", "综上",
]
SOFT_CONNECTIVES = ["然而", "因此", "因而", "从而", "与此同时", "并且", "而且"]

TEMPLATES = [
    r"在当今社会[，,]?",
    r"随着[^。\n]{0,18}的(?:不断|快速|飞速|迅猛|持续)?(?:发展|进步|普及|推广)[，,]?",
    r"在这个[^。\n]{0,10}的时代[，,]?",
    r"让我们(?:一起)?(?:来)?(?:看看|探讨|聊聊|走进)[，,]?",
    r"众所周知[，,]?",
    r"不可否认(?:的是)?[，,]?",
    r"毋庸置疑[，,]?",
    r"相信(?:很多|不少人|大家)[^。\n]{0,8}都",
    r"不难发现[，,]?",
    r"在我看来[，,]",
]

BUZZ = [
    "赋能", "抓手", "闭环", "护城河", "顶层设计", "组合拳", "方法论", "颗粒度",
    "价值锚点", "底层逻辑", "全链路", "降本增效", "场景化", "生态位", "协同效应",
    "对齐", "拉通", "沉淀", "复用", "破圈", "发力", "加持", "锚定", "洞察",
]

MODIFIERS = [
    "极大地", "显著地", "全面地", "有效地", "深入地", "持续地", "大幅度地",
    "进一步", "愈发", "更加", "充分", "高度重视", "全面提升", "不断优化",
    "至关重要", "不可或缺", "不容忽视", "举足轻重", "相辅相成", "相得益彰",
    "刻不容缓", "势在必行", "层出不穷", "琳琅满目", "耳目一新", "事半功倍",
    "水到渠成", "如火如荼", "方兴未艾", "日新月异", "各有千秋", "一应俱全",
    "前所未有", "诸多", "无处不在", "深度融合", "深刻变革", "大有可为",
]

# 句首边界：段首、句首、冒号/分号之后
_BOUNDARY = set("。！？!?…\n")

# 人味信号：第一人称经验、口语、限定语
HUMAN_MARKERS = [
    "我觉得", "我认为", "说实话", "老实说", "说真的", "其实", "大概", "可能",
    "我记得", "后来", "当时", "那天", "说白了", "反正", "干脆", "结果",
    "挺", "蛮", "有点儿", "有点", "估计", "好像", "居然", "竟然", "偏偏",
]

# 具体锚点：数字、日期、引号内的话、英文词、体感动作
CONCRETE_RE = re.compile(
    r"\d+(?:\.\d+)?(?:%|％|元|块|个|篇|天|年|月|日|小时|分钟|岁|次|遍|公里|米|斤)?"
    r"|(?:今天|昨天|前天|上周|上个月|去年|凌晨|半夜|早上|傍晚)"
    r"|[“\"「『][^”\"」』]{1,40}[”\"」』]"
    r"|[A-Za-z]{2,}"
    r"|(?:逛|蹲|啃|拎|摔|熬|堵|挤|翻|扒|捅|挠|盯|吼|叹气|皱眉|咽|喘)"
)

BULLET_RE = re.compile(r"^\s*(?:\d+[.、)）]|[（(]\d+[)）]|[①-⑩]|[-*·•])\s*", re.M)
CLOSING_RE = re.compile(r"(?:综上|总之|总而言之|希望|相信|让我们|未来可期|值得拥有)[^。]{0,20}[。！]?\s*$")


# ---------------------------------------------------------------- 特征

@dataclass
class Feature:
    id: str
    label: str
    weight: float
    score: float
    detail: str
    evidence: list[str] = field(default_factory=list)


def f_connectives(text: str, n: int) -> Feature:
    hits: list[tuple[int, str]] = []
    for w in HARD_CONNECTIVES:
        for m in re.finditer(re.escape(w), text):
            s = m.start()
            prev = text[s - 1] if s > 0 else "\n"
            # 只统计句首/段首的过渡词，句中出现的「最后」之类不算
            if s == 0 or prev in _BOUNDARY or prev in "：:，,":
                hits.append((s, w))
    hits.sort()
    d = per100(len(hits), n)
    score = clamp((d - 0.35) / 2.2)
    ev = [text[max(0, i - 6): i + 14].replace("\n", " ") for i, _ in hits[:4]]
    detail = f"命中 {len(hits)} 处过渡词（{d:.2f}/百字）"
    return Feature("connectives", "模板化过渡词", 0.15, score, detail, ev)


def f_templates(text: str, n: int) -> Feature:
    hits = []
    for pat in TEMPLATES:
        for m in re.finditer(pat, text):
            hits.append(m)
    hits.sort(key=lambda m: m.start())
    d = per100(len(hits), n)
    score = clamp((d - 0.12) / 0.95)
    ev = [snippet(text, m) for m in hits[:4]]
    detail = f"命中 {len(hits)} 处 AI 套话开头" if hits else "没有明显的套话开头"
    return Feature("templates", "套话/模板开头", 0.14, score, detail, ev)


def f_buzz(text: str, n: int) -> Feature:
    found: list[str] = []
    for w in BUZZ + MODIFIERS:
        c = text.count(w)
        if c:
            found.extend([w] * c)
    d = per100(len(found), n)
    score = clamp((d - 0.45) / 1.9)
    uniq = list(dict.fromkeys(found))
    detail = f"空话/程度词 {len(found)} 处" + (f"：{'、'.join(uniq[:6])}" if uniq else "")
    return Feature("buzz", "空话与程度词堆砌", 0.12, score, detail, uniq[:6])


def f_sentence_uniformity(text: str, n: int) -> Feature:
    sents = split_sentences(text)
    lens = [len(s) for s in sents if len(s) >= 4]
    if len(lens) < 4:
        return Feature("sentence_uniformity", "句长过于均匀", 0.13, 0.45,
                       "句子太少，无法判断节奏", [s[:24] for s in sents[:3]])
    mean = sum(lens) / len(lens)
    var = sum((x - mean) ** 2 for x in lens) / len(lens)
    cv = math.sqrt(var) / max(mean, 1)
    score = clamp((0.52 - cv) / 0.28)
    detail = f"句长变异系数 {cv:.2f}（人写通常 >0.5，越小人越像机器）"
    return Feature("sentence_uniformity", "句长过于均匀", 0.13, score, detail,
                   [f"{x} 字" for x in sorted(lens)[:3]] + [f"{x} 字" for x in sorted(lens)[-2:]])


def f_burstiness(text: str, n: int) -> Feature:
    lens = [len(s) for s in split_sentences(text) if len(s) >= 3]
    if len(lens) < 4:
        return Feature("burstiness", "节奏缺少起伏", 0.07, 0.45, "句子太少", [])
    mean = sum(lens) / len(lens)
    diffs = [abs(lens[i + 1] - lens[i]) for i in range(len(lens) - 1)]
    b = (sum(diffs) / len(diffs)) / max(mean, 1)
    score = clamp((0.42 - b) / 0.30)
    detail = f"相邻句长波动 {b:.2f}（人写起伏更大）"
    return Feature("burstiness", "节奏缺少起伏", 0.07, score, detail, [])


def f_paragraph_uniformity(text: str, n: int) -> Feature:
    paras = split_paragraphs(text)
    counts = [len(split_sentences(p)) for p in paras]
    counts = [c for c in counts if c > 0]
    if len(counts) < 3 or sum(counts) / len(counts) < 2.5:
        return Feature("paragraph_uniformity", "段落像复制粘贴", 0.07, 0.35,
                       "段落过少或过短，判断不可靠", [])
    mean = sum(counts) / len(counts)
    var = sum((c - mean) ** 2 for c in counts) / len(counts)
    cv = math.sqrt(var) / max(mean, 1)
    score = min(clamp((0.55 - cv) / 0.45), 0.85)
    detail = f"每段句数 {'/'.join(map(str, counts))}，变异系数 {cv:.2f}"
    return Feature("paragraph_uniformity", "段落像复制粘贴", 0.07, score, detail,
                   [f"第{i + 1}段 {c} 句" for i, c in enumerate(counts[:5])])


def f_concreteness(text: str, n: int) -> Feature:
    hits = CONCRETE_RE.findall(text)
    d = per100(len(hits), n)
    score = clamp((1.05 - d) / 1.05)
    detail = f"具体细节密度 {d:.2f}/百字（数字、时间、引语、体感动作）"
    return Feature("concreteness", "缺具体细节", 0.13, score, detail,
                   list(dict.fromkeys(hits))[:6])


def f_punctuation(text: str, n: int) -> Feature:
    dash = per100(text.count("——"), n)
    colon = per100(text.count("："), n)
    dash_s = clamp(dash / 0.55)
    colon_s = clamp((colon - 0.35) / 1.2)
    score = clamp(0.55 * dash_s + 0.45 * colon_s)
    detail = f"破折号 {text.count('——')} 处、冒号 {text.count('：')} 处（AI 偏爱排比式冒号）"
    return Feature("punctuation", "标点过于仪式化", 0.06, score, detail, [])


def f_human_markers(text: str, n: int) -> Feature:
    cnt = sum(text.count(w) for w in HUMAN_MARKERS)
    d = per100(cnt, n)
    score = clamp((0.95 - d) / 0.95)
    detail = f"口语/经验词 {cnt} 处（{d:.2f}/百字）"
    return Feature("human_markers", "没有人称与限定语", 0.07, score, detail, [])


def f_structure(text: str, n: int) -> Feature:
    bullets = len(BULLET_RE.findall(text))
    lines = max(len([ln for ln in text.split("\n") if ln.strip()]), 1)
    bullet_ratio = bullets / lines
    closing = 1.0 if CLOSING_RE.search(text) else 0.0
    score = clamp(bullet_ratio * 1.6 + closing * 0.45)
    detail = f"条目化标记 {bullets} 处；{'有' if closing else '没有'}总结式收尾"
    return Feature("structure", "结构化收尾", 0.06, score, detail, [])


# ---------------------------------------------------------------- 汇总

LEVELS = [
    (0.25, "human", "人味很足"),
    (0.45, "light", "轻微 AI 腔"),
    (0.65, "medium", "AI 味明显"),
    (1.01, "high", "AI 味很重"),
]


def analyze(text: str) -> dict:
    text = (text or "").strip()
    if not text:
        return {"score": 0, "level": {"key": "empty", "label": "空文本"}, "features": [],
                "stats": {"chars": 0, "sentences": 0, "paragraphs": 0, "avg_sentence": 0},
                "note": "没有内容可分析"}

    n = len(text)
    fns = [f_connectives, f_templates, f_buzz, f_sentence_uniformity, f_burstiness,
           f_paragraph_uniformity, f_concreteness, f_punctuation, f_human_markers, f_structure]
    feats = [fn(text, n) for fn in fns]
    total = sum(f.weight * f.score for f in feats)
    score = int(round(clamp(total) * 100))

    key, label = "high", "AI 味很重"
    for th, k, lb in LEVELS:
        if total <= th:
            key, label = k, lb
            break

    lens = [len(s) for s in split_sentences(text)] or [0]
    stats = {
        "chars": n,
        "sentences": len(lens),
        "paragraphs": len(split_paragraphs(text)),
        "avg_sentence": round(sum(lens) / max(len(lens), 1), 1),
    }

    feats.sort(key=lambda f: f.weight * f.score, reverse=True)
    return {
        "score": score,
        "level": {"key": key, "label": label},
        "features": [
            {"id": f.id, "label": f.label, "weight": f.weight,
             "score": round(f.score * 100), "contribution": round(f.weight * f.score * 100, 1),
             "detail": f.detail, "evidence": f.evidence}
            for f in feats
        ],
        "stats": stats,
    }


if __name__ == "__main__":
    import sys

    data = sys.stdin.read() if not sys.argv[1:] else sys.argv[1]
    r = analyze(data)
    print(f"AI 味指数 {r['score']}（{r['level']['label']}）")
    for f in r["features"]:
        print(f"  - {f['label']}: {f['score']}  {f['detail']}")