# -*- coding: utf-8 -*-
"""本地 humanizer（12B）调用 + best-of-N + 朱雀打分。

这个模型是「文本续写」模型，不是聊天模型：必须按它训练时的格式拼提示词，
否则效果会明显变差（见模型卡 USAGE.zh.md 第 1 节）。

用法：
    python tools/humanizer_local.py eval/out/10_A.txt --n 3
    python tools/humanizer_local.py eval/out/10_A.txt --n 5 --base http://127.0.0.1:1234/v1

前提：本地跑着一个 OpenAI 兼容服务（LM Studio / llama-server / Ollama），
      模型名用 --model 指定（LM Studio 里显示的那个名字）。
"""
from __future__ import annotations

import argparse
import io
import json
import statistics
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app.chunking import split_chunks  # noqa: E402
from zhuque_gw import classify  # noqa: E402

INSTR = """Rewrite the text below so it reads like a person wrote it, not a language model.

Reorganize it as you see fit. Vary sentence length on purpose. Cut hedging,
throat-clearing, and any sentence that only announces what comes next.
Prefer the concrete word over the abstract one. It is fine to sound uneven.

Every fact, number, unit, date, name and quotation must survive unchanged.
Write in the same language as the draft."""


def build_prompt(draft: str) -> str:
    return f"{INSTR}\n\n{draft.strip()}\n\n### Rewritten:\n\n"


def humanize(base: str, model: str, text: str, timeout: float = 1800) -> str:
    """长文自动分块，逐块改写后拼接。"""
    chunks = split_chunks(text)
    if len(chunks) <= 1:
        return _humanize_once(base, model, text, timeout)
    parts = [_humanize_once(base, model, c, timeout) for c in chunks]
    return "\n\n".join(p for p in parts if p)


def _humanize_once(base: str, model: str, text: str, timeout: float = 1800) -> str:
    payload = {
        "model": model,
        "prompt": build_prompt(text),
        # 模型卡要求：temperature 1.0、top_p 0.95、top_k 关、min_p 关、重复惩罚 1.0
        "temperature": 1.0,
        "top_p": 0.95,
        "top_k": 0,
        "min_p": 0.0,
        "repeat_penalty": 1.0,
        "max_tokens": 1200,
        "stream": True,
    }
    out = []
    with httpx.Client(timeout=timeout, trust_env=False) as c:
        with c.stream("POST", f"{base.rstrip('/')}/completions", json=payload) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.startswith("data: "):
                    continue
                chunk = line[6:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    data = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                piece = (data.get("choices") or [{}])[0].get("text") or ""
                if piece:
                    out.append(piece)
    return "".join(out).strip()


def score(text: str) -> tuple[float, int]:
    body = classify(text).get("body") or {}
    segs = body.get("segment_labels") or []
    return float(body.get("softmax_confidence") or 0), (segs[0]["label"] if segs else -1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--n", type=int, default=3, help="生成几个候选")
    ap.add_argument("--base", default="http://127.0.0.1:1234/v1")
    ap.add_argument("--model", default="humanizer")
    ap.add_argument("--out", default="data/best_candidate.txt")
    args = ap.parse_args()

    text = io.open(args.file, encoding="utf-8").read().strip()
    base_score, base_label = score(text)
    print(f"原文 {len(text)}字  AI概率 {base_score:.4f} label={base_label}\n")

    results = []
    for i in range(args.n):
        try:
            out = humanize(args.base, args.model, text)
        except Exception as exc:
            print(f"  第{i + 1}次 调用失败 {type(exc).__name__}: {str(exc)[:100]}")
            continue
        if not out:
            print(f"  第{i + 1}次 空结果")
            continue
        s, label = score(out)
        results.append((s, label, out))
        print(f"  第{i + 1}次 {s:.4f} label={label} {len(out)}字", flush=True)

    if not results:
        print("没有拿到有效结果")
        return

    scores = [r[0] for r in results]
    best = min(results, key=lambda r: r[0])
    print(f"\n最低 {min(scores):.4f}  中位 {statistics.median(scores):.4f}  最高 {max(scores):.4f}")
    io.open(args.out, "w", encoding="utf-8").write(best[2])
    print(f"最佳一版已存到 {args.out}\n\n预览：\n{best[2][:300]}")


if __name__ == "__main__":
    main()