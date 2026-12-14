# -*- coding: utf-8 -*-
"""探索提示词之外的其他改写思路，并用朱雀 API 打分。

思路：
1. 递归改写（连改 3 遍）
2. 翻译往返（中 → 英 → 中）
3. 文体转换（议论文 → 第一人称个人随笔）
4. 组合拳（翻译往返 + 递归）
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from zhuque_gw import classify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import load_config  # noqa: E402
from app.llm import LLMClient  # noqa: E402

BASE = "http://127.0.0.1:8848"
SRC = sys.argv[1] if len(sys.argv) > 1 else "eval/out/10_A.txt"
text = io.open(SRC, encoding="utf-8").read().strip()


def score(t: str) -> float:
    body = classify(t).get("body") or {}
    return float(body.get("softmax_confidence") or 0)


def rewrite_via_app(t: str, strength: float = 0.75) -> str:
    with httpx.Client(base_url=BASE, timeout=300) as c:
        return c.post("/api/rewrite", json={"text": t, "engine": "hybrid",
                                            "strength": strength}).json()["text"]


def main() -> None:
    llm = LLMClient(load_config())
    print(f"原文 {SRC}：{score(text):.4f}\n")

    # 1. 递归改写
    cur = text
    print("【1】递归改写")
    for i in range(3):
        cur = rewrite_via_app(cur, 0.75)
        print(f"  第{i + 1}轮 {score(cur):.4f}  {len(cur)}字", flush=True)

    # 2. 翻译往返
    print("\n【2】翻译往返（中→英→中）")
    en = llm.chat([
        {"role": "system", "content": "你是翻译。只输出译文，不要解释。"},
        {"role": "user", "content": f"把下面这段中文翻译成英文：\n\n{text}"},
    ], temperature=0.3)
    zh = llm.chat([
        {"role": "system", "content": "你是翻译。只输出译文，不要解释。"},
        {"role": "user", "content": f"把下面这段英文翻译成地道的中文：\n\n{en}"},
    ], temperature=0.3)
    print(f"  往返后 {score(zh):.4f}  {len(zh)}字")

    # 3. 文体转换：议论文 → 第一人称随笔
    print("\n【3】文体转换（第一人称个人随笔）")
    narrative = llm.chat([
        {"role": "system", "content": "你是中文写作者，只输出正文。"},
        {"role": "user", "content": (
            "把下面这篇评论改写成第一人称的个人随笔：用具体的时间地点、一次亲身经历开场，"
            "用叙述代替议论，口语化，长短句交错，不要总结段。保持原意，字数不少于原文的 80%。\n\n"
            + text
        )},
    ], temperature=0.9)
    print(f"  随笔化 {score(narrative):.4f}  {len(narrative)}字")
    io.open("data/method_narrative.txt", "w", encoding="utf-8").write(narrative)

    # 4. 组合：翻译往返 + 递归
    print("\n【4】组合（往返后再递归一次）")
    combo = rewrite_via_app(zh, 0.75)
    print(f"  组合后 {score(combo):.4f}  {len(combo)}字")


if __name__ == "__main__":
    main()