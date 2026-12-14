"""长文分块：把超过上下文的长文切成可改写的片段。

原则：
1. 优先按空行分段，尽量不把一段拆开；
2. 单段过长时按句号切；
3. 还是过长就硬切（极少发生）。
"""

from __future__ import annotations

import re

DEFAULT_MAX = 800


def split_chunks(text: str, max_chars: int = DEFAULT_MAX) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    cur = ""

    def flush() -> None:
        nonlocal cur
        if cur:
            chunks.append(cur)
            cur = ""

    for para in paras:
        if len(para) > max_chars:
            flush()
            sents = [s for s in re.split(r"(?<=[。！？!?])", para) if s.strip()]
            for sent in sents:
                if len(sent) > max_chars:
                    flush()
                    for i in range(0, len(sent), max_chars):
                        chunks.append(sent[i:i + max_chars])
                    continue
                if len(cur) + len(sent) <= max_chars:
                    cur += sent
                else:
                    flush()
                    cur = sent
            flush()
            continue

        if not cur:
            cur = para
        elif len(cur) + len(para) + 2 <= max_chars:
            cur = f"{cur}\n\n{para}"
        else:
            flush()
            cur = para

    flush()
    return chunks