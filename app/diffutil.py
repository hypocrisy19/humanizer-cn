"""文本差异渲染：按段落对齐，段落内做字符级 diff，输出可直接插入页面的 HTML。"""

from __future__ import annotations

import difflib
import html
import re


def split_paras(text: str) -> list[str]:
    if re.search(r"\n\s*\n", text):
        parts = re.split(r"\n\s*\n", text)
    else:
        parts = text.split("\n")
    return [p.strip() for p in parts if p.strip()]


def _esc(s: str) -> str:
    return html.escape(s).replace("\n", "<br>")


def char_diff(a: str, b: str) -> tuple[str, str]:
    """返回 (原文高亮 HTML, 改写后高亮 HTML)。"""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    left: list[str] = []
    right: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            seg = _esc(a[i1:i2])
            left.append(seg)
            right.append(seg)
        elif tag == "delete":
            left.append(f"<del>{_esc(a[i1:i2])}</del>")
        elif tag == "insert":
            right.append(f"<ins>{_esc(b[j1:j2])}</ins>")
        else:
            left.append(f"<del>{_esc(a[i1:i2])}</del>")
            right.append(f"<ins>{_esc(b[j1:j2])}</ins>")
    return "".join(left), "".join(right)


def diff_blocks(a: str, b: str) -> list[dict]:
    pa, pb = split_paras(a), split_paras(b)
    out: list[dict] = []
    sm = difflib.SequenceMatcher(None, pa, pb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out.append({"type": "same", "orig": _esc(pa[i1 + k]), "new": _esc(pb[j1 + k])})
        elif tag == "replace":
            paired = min(i2 - i1, j2 - j1)
            for k in range(paired):
                left, right = char_diff(pa[i1 + k], pb[j1 + k])
                out.append({"type": "mod", "orig": left, "new": right})
            for k in range(paired, i2 - i1):
                out.append({"type": "del", "orig": _esc(pa[i1 + k]), "new": ""})
            for k in range(paired, j2 - j1):
                out.append({"type": "ins", "orig": "", "new": _esc(pb[j1 + k])})
        elif tag == "delete":
            for k in range(i1, i2):
                out.append({"type": "del", "orig": _esc(pa[k]), "new": ""})
        else:
            for k in range(j1, j2):
                out.append({"type": "ins", "orig": "", "new": _esc(pb[k])})
    return out