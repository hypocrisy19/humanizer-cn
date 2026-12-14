"""规则改写引擎：完全离线、确定性、可解释。

目标不是「写得更好」，而是拆掉最显眼的机器痕迹：
套话开头、作文式过渡词、空话与程度词、过于均匀的长句、仪式化标点。

所有改动都有保真护栏：数字、日期、引号内引用、英文词一旦被某个规则改动，
该规则整体回滚，保证不会把事实改没了。
"""

from __future__ import annotations

import re
from collections import Counter

# ---------------------------------------------------------------- 保真护栏

PROTECTED_RE = re.compile(
    r"\d+(?:\.\d+)?(?:%|％|元|块|个|篇|天|年|月|日|小时|分钟|岁|次|倍)?"
    r"|[A-Za-z]{2,}"
    r"|[“\"「『][^”\"」』]{1,60}[”\"」』]"
)


def _guard(text: str, fn):
    before = Counter(PROTECTED_RE.findall(text))
    new, cnt = fn(text)
    if not new or new == text or not cnt:
        return text, 0
    after = Counter(PROTECTED_RE.findall(new))
    for token, need in before.items():
        if after.get(token, 0) < need:
            return text, 0
    return new, cnt


# ---------------------------------------------------------------- 术语白名单

_BAD_TERM_CHARS = set("。！？!?；;\n\r")


def _mask_terms(text: str, terms: list[str] | None) -> tuple[str, dict[str, str]]:
    """把白名单里的词换成私有区占位符，规则跑完再还原，保证它不被改。"""
    mapping: dict[str, str] = {}
    if not terms:
        return text, mapping
    cleaned = sorted({t.strip() for t in terms if t and t.strip()}, key=len, reverse=True)
    for idx, term in enumerate(cleaned):
        if len(term) < 2 or any(ch in _BAD_TERM_CHARS for ch in term):
            continue
        if term not in text:
            continue
        placeholder = chr(0xE000 + idx)
        mapping[placeholder] = term
        text = text.replace(term, placeholder)
    return text, mapping


def _unmask_terms(text: str, mapping: dict[str, str]) -> str:
    for placeholder, term in mapping.items():
        text = text.replace(placeholder, term)
    return text


# ---------------------------------------------------------------- 规则集合

# 1) 句首/段首的作文式过渡词，直接拿掉
DROP_CONNECTIVES = [
    "首先", "其次", "再次", "此外", "另外", "与此同时", "换句话说", "换言之",
    "简而言之", "总而言之", "综上所述", "总的来说", "值得注意的是", "需要注意的是",
    "值得一提的是", "由此可见", "基于此", "在此基础之上", "总之", "综上",
    "一方面", "另一方面", "不仅如此", "更重要的是", "毫无疑问", "显而易见",
]
_DROP_RE = re.compile(
    r"(?P<pre>^|[。！？!?…\n；;])(?P<ws>[ \t　]*)"
    r"(?:" + "|".join(re.escape(w) for w in sorted(DROP_CONNECTIVES, key=len, reverse=True)) + r")"
    r"[，,、：:]?"
)


def _drop_connectives(text: str):
    new, n = _DROP_RE.subn(lambda m: m.group("pre"), text)
    return new, n


# 2) 句首连接词口语化
SOFTEN = {
    "然而": "不过", "因此": "所以", "因而": "所以", "从而": "这样",
    "并且": "而且", "不仅": "不光", "即便": "就算", "即使": "哪怕",
    "无论如何": "不管怎样", "除此之外": "还有", "终究": "到底",
    "与此同时": "这时候", "显而易见": "很明显",
}
_SOFTEN_RE = re.compile(
    r"(?P<pre>^|[。！？!?…\n])(?P<ws>[ \t　]*)(?:"
    + "|".join(re.escape(w) for w in sorted(SOFTEN, key=len, reverse=True))
    + r")"
)


def _soften_connectives(text: str):
    def rep(m: re.Match) -> str:
        word = m.group(0)[len(m.group("pre")) + len(m.group("ws")):]
        return m.group("pre") + m.group("ws") + SOFTEN.get(word, word)

    return _SOFTEN_RE.subn(rep, text)


# 3) 套话开头
TEMPLATE_RULES = [
    (re.compile(r"在当今社会[，,]?\s*"), ""),
    (re.compile(r"在当今[^。\n]{0,6}时代[，,]?\s*"), ""),
    (re.compile(r"随着([^。\n]{0,18}?)的(?:不断|快速|飞速|迅猛|持续)?(?:发展|进步|普及|推广)[，,]"),
     "这几年，"),
    (re.compile(r"在这个([^。\n]{0,10})的时代[，,]"), "现在，"),
    (re.compile(r"让我们(?:一起)?(?:来)?(?:看看|探讨|聊聊|走进)[，,]?"), "看看"),
    (re.compile(r"众所周知[，,]"), "大家都知道，"),
    (re.compile(r"不可否认(?:的是)?[，,]"), ""),
    (re.compile(r"毋庸置疑[，,]"), ""),
    (re.compile(r"不难发现[，,]"), ""),
    (re.compile(r"在我看来[，,]"), "我觉得，"),
    (re.compile(r"相信(?:很多|不少人|大家)([^。\n]{0,8})都"), r"估计不少人\1都"),
]


def _scrub_templates(text: str):
    n = 0
    for pat, repl in TEMPLATE_RULES:
        text, k = pat.subn(repl, text)
        n += k
    return text, n


# 4) 互联网黑话 / 空词 → 大白话
BUZZ_MAP = {
    "赋能": "帮上忙", "抓手": "切入点", "闭环": "串起来", "护城河": "优势",
    "顶层设计": "整体规划", "组合拳": "一套办法", "方法论": "做法",
    "颗粒度": "细致程度", "价值锚点": "卖点", "底层逻辑": "根子上的道理",
    "全链路": "从头到尾", "降本增效": "省钱省力", "场景化": "按场景",
    "协同效应": "配合效果", "对齐": "同步", "拉通": "打通", "沉淀": "积累",
    "复用": "重复使用", "破圈": "出圈", "加持": "帮忙", "锚定": "认定",
    "洞察": "看明白", "生态位": "位置", "生态": "圈子", "维度": "角度",
    "发力": "使劲", "布局": "铺开", "深耕": "长期做", "痛点": "麻烦",
    "打造": "做", "助力": "帮着", "抓手": "切入点",
}
_BUZZ_RE = re.compile("|".join(re.escape(w) for w in sorted(BUZZ_MAP, key=len, reverse=True)))

# 先修整句搭配，再逐词翻译，避免出现「形成串起来」这种读不通的组合
PHRASE_RULES = [
    (re.compile(r"形成闭环"), "把流程走通"),
    (re.compile(r"打造闭环"), "把流程走通"),
    (re.compile(r"闭环思维"), "一条龙思路"),
]


def _plain_buzz(text: str):
    n = 0
    for pat, repl in PHRASE_RULES:
        text, k = pat.subn(repl, text)
        n += k
    text, k = _BUZZ_RE.subn(lambda m: BUZZ_MAP[m.group(0)], text)
    return text, n + k


# 5) 程度副词 / 空修饰
ADVERB_RULES = [
    (re.compile(r"极大地"), ""),
    (re.compile(r"显著地"), ""),
    (re.compile(r"全面地"), ""),
    (re.compile(r"有效地"), ""),
    (re.compile(r"深入地"), ""),
    (re.compile(r"大幅度地"), ""),
    (re.compile(r"持续地"), "一直"),
    (re.compile(r"愈发"), "越来越"),
    (re.compile(r"更加"), "更"),
    (re.compile(r"进一步(?=[提升推加优完改扩做])"), ""),
    (re.compile(r"高度重视"), "很重视"),
    (re.compile(r"全面提升"), "提高"),
    (re.compile(r"不断优化"), "一直在改"),
    (re.compile(r"至关重要"), "很关键"),
    (re.compile(r"不可或缺"), "少不了"),
    (re.compile(r"不容忽视"), "不能小看"),
    (re.compile(r"深刻变革"), "不小的变化"),
    (re.compile(r"无可替代"), "换不掉"),
    (re.compile(r"举足轻重"), "分量不轻"),
    (re.compile(r"相辅相成"), "互相成全"),
    (re.compile(r"相得益彰"), "配起来更好"),
    (re.compile(r"刻不容缓"), "拖不得"),
    (re.compile(r"势在必行"), "非做不可"),
    (re.compile(r"层出不穷"), "一个接一个"),
    (re.compile(r"琳琅满目"), "多到挑花眼"),
    (re.compile(r"耳目一新"), "挺新鲜"),
    (re.compile(r"事半功倍"), "省一半力气"),
    (re.compile(r"水到渠成"), "自然就成了"),
    (re.compile(r"如火如荼"), "搞得热火朝天"),
    (re.compile(r"方兴未艾"), "刚起步"),
    (re.compile(r"日新月异"), "一天一个样"),
    (re.compile(r"各有千秋"), "各有各的好"),
    (re.compile(r"一应俱全"), "啥都有"),
    (re.compile(r"前所未有"), "从没有过"),
    (re.compile(r"诸多"), "不少"),
    (re.compile(r"无处不在"), "到处都是"),
    (re.compile(r"深度融合"), "搅在一起"),
]


def _soften_modifiers(text: str):
    n = 0
    for pat, repl in ADVERB_RULES:
        text, k = pat.subn(repl, text)
        n += k
    return text, n


# 6) 条目序号
ORDINAL_RE = re.compile(
    r"(?P<pre>^|[。！？!?…\n])(?P<ws>[ \t　]*)(?:第[一二三四五六七八九十]|其[一二三四五六七八九十])[，,、：:]?"
)


def _drop_ordinals(text: str):
    return ORDINAL_RE.subn(lambda m: m.group("pre"), text)


# 7) 长句拆分
def _split_long_sentences(text: str, min_len: int = 62):
    out = []
    n = 0
    for para in text.split("\n"):
        sents = re.split(r"(?<=[。！？!?])", para)
        kept = []
        for s in sents:
            if len(s) > min_len and "，" in s:
                parts = s.split("，")
                if len(parts) >= 2:
                    mid = max(1, len(parts) // 2)
                    left = "，".join(parts[:mid])
                    right = "，".join(parts[mid:])
                    if not left.endswith(("。", "！", "？", "…")):
                        left += "。"
                    right = re.sub(r"^(?:并且|而且|同时|但是|但|所以|因此|以及|另外)[，,]?", "", right)
                    kept.append(left + right)
                    n += 1
                    continue
            kept.append(s)
        out.append("".join(kept))
    return "\n".join(out), n


# 8) 段落打散
def _split_paragraphs(text: str, per_chunk: int = 3):
    out = []
    n = 0
    for para in text.split("\n"):
        if not para.strip():
            out.append(para)
            continue
        sents = [s for s in re.split(r"(?<=[。！？!?])", para) if s.strip()]
        if len(sents) >= per_chunk + 2:
            chunks = ["".join(sents[i:i + per_chunk]) for i in range(0, len(sents), per_chunk)]
            out.append("\n\n".join(chunks))
            n += 1
        else:
            out.append(para)
    return "\n".join(out), n


# 9) 破折号减量
def _trim_dashes(text: str):
    positions = [m.start() for m in re.finditer("——", text)]
    if len(positions) <= 1:
        return text, 0
    out, last, n = [], 0, 0
    for i, pos in enumerate(positions):
        if i == 0:
            continue
        out.append(text[last:pos])
        out.append("，")
        last = pos + 2
        n += 1
    out.append(text[last:])
    return "".join(out), n


# 10) 注入人味锚点（谨慎，最多两处）
HEDGES = ["说实话，", "其实，", "老实说，"]


def _inject_hedges(text: str, limit: int = 2):
    paras = text.split("\n")
    n = 0
    for i in range(1, len(paras)):
        if n >= limit:
            break
        p = paras[i].strip()
        if len(p) < 24 or not p:
            continue
        if p.startswith(("说实话", "其实", "老实说", "不过", "但是")) or re.match(r"^[\d“\"「『《]", p):
            continue
        paras[i] = HEDGES[n % len(HEDGES)] + p
        n += 1
    return "\n".join(paras), n


# ---------------------------------------------------------------- 收尾清理

def _tidy(text: str) -> str:
    text = re.sub(r"[ \t　]+", "", text) if not re.search(r"[A-Za-z]", text) else re.sub(r"[ \t　]{2,}", " ", text)
    text = re.sub(r"([，,]){2,}", "，", text)
    text = re.sub(r"。\s*[，,]", "。", text)
    text = re.sub(r"[，,]\s*。", "。", text)
    text = re.sub(r"[，,]\s*[，,]", "，", text)
    text = re.sub(r"\n[ \t　]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"^[，,、：:\s]+", "", text)
    return text.strip()


# ---------------------------------------------------------------- 编排

OPS = [
    ("connectives", 0.10, _drop_connectives),
    ("soften", 0.20, _soften_connectives),
    ("templates", 0.25, _scrub_templates),
    ("buzzwords", 0.15, _plain_buzz),
    ("modifiers", 0.20, _soften_modifiers),
    ("ordinals", 0.35, _drop_ordinals),
    ("long_sentences", 0.50, _split_long_sentences),
    ("dashes", 0.40, _trim_dashes),
    ("paragraphs", 0.70, _split_paragraphs),
    ("hedges", 0.80, _inject_hedges),
]

OP_LABELS = {
    "connectives": "拆掉过渡词",
    "soften": "连接词口语化",
    "templates": "删除套话开头",
    "buzzwords": "黑话翻译成大白话",
    "modifiers": "去掉程度词与四字空话",
    "ordinals": "去掉条目序号",
    "long_sentences": "长句切开",
    "dashes": "破折号减量",
    "paragraphs": "段落打散",
    "hedges": "补人味锚点",
}


def apply_rules(text: str, strength: float = 0.6,
                whitelist: list[str] | None = None) -> tuple[str, dict[str, int]]:
    """按强度应用全部规则，返回 (新文本, {规则名: 改动次数})。

    whitelist 里的术语会被临时占位保护，不会被任何规则改写。
    """
    strength = max(0.0, min(1.0, float(strength)))
    text = (text or "").strip()
    applied: dict[str, int] = {}
    if not text:
        return text, applied

    text, masked = _mask_terms(text, whitelist)

    for name, threshold, fn in OPS:
        if strength + 1e-9 < threshold:
            continue
        new, cnt = _guard(text, fn)
        if cnt and new and new != text:
            applied[name] = applied.get(name, 0) + cnt
            text = new

    text = _unmask_terms(_tidy(text), masked)
    return text, applied


def describe(applied: dict[str, int]) -> list[str]:
    return [f"{OP_LABELS.get(k, k)} ×{v}" for k, v in applied.items() if v]