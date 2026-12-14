# -*- coding: utf-8 -*-
"""一键改写：读一篇文章 → 生成多版 → 朱雀打分 → 事实核对 → 挑最好的一版。

用法：
    python tools/run_article.py 文章.md
    python tools/run_article.py 文章.md --n 4 --threshold 0.5

它会：
1. 检查本地 llama-server，没起就自动拉起（-ngl 24）；
2. 生成 N 个候选版本（本地 12B humanizer，长文自动分块）；
3. 每个版本调用朱雀 API 打分（AI 概率，越低越像人）；
4. 核对数字、日期、引号内容有没有丢；
5. 挑「事实完整 + 没有风格问题 + 分数最低」的那版，写到 output/；
6. 把这次记录追加到 data/records.jsonl。
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app.batch import DEFAULT_THRESHOLD, process_text  # noqa: E402

SERVER_EXE = ROOT / "tools" / "llama" / "llama-server.exe"
MODEL = ROOT / "models" / "humanizer-12b-Q3-QAT.gguf"
LABELS = {0: "人工", 1: "AI", 2: "疑似"}


def ensure_server(timeout: float = 180) -> bool:
    def up() -> bool:
        try:
            return httpx.get("http://127.0.0.1:8081/health", timeout=5,
                             trust_env=False).status_code == 200
        except httpx.HTTPError:
            return False

    if up():
        print("✓ 本地服务已在运行")
        return True
    if not SERVER_EXE.exists() or not MODEL.exists():
        print(f"✗ 找不到 llama-server 或模型文件\n  {SERVER_EXE}\n  {MODEL}")
        return False

    print("→ 正在启动本地模型服务（约 30 秒）…")
    subprocess.Popen(
        [str(SERVER_EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8081",
         "-ngl", "24", "-c", "4096", "-t", "8", "-b", "512", "-ub", "512", "--no-warmup"],
        cwd=str(ROOT / "tools" / "llama"),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    started = time.time()
    while time.time() - started < timeout:
        if up():
            print("✓ 服务已就绪")
            return True
        time.sleep(3)
    print("✗ 服务启动超时")
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", help="要改写的文章（txt/md）")
    ap.add_argument("--n", type=int, default=3, help="生成几个候选，默认 3")
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    ap.add_argument("--outdir", default="output")
    args = ap.parse_args()

    src = Path(args.file)
    if not src.exists():
        sys.exit(f"找不到文件：{src}")
    text = io.open(src, encoding="utf-8").read().strip()
    if not text:
        sys.exit("文件是空的")

    print(f"\n文章：{src.name}  {len(text)} 字")
    if not ensure_server():
        sys.exit(1)

    def on_candidate(c: dict) -> None:
        if "error" in c:
            print(f"→ 第 {c['index']} 版 失败：{c['error']}")
            return
        passed = c["score"] is not None and c["score"] < args.threshold
        extra = ""
        if c["missing"]:
            extra += f"  缺失事实 {'、'.join(c['missing'])}"
        if c.get("negation"):
            extra += f"  否定词 {c['negation']['before']}→{c['negation']['after']}"
        if c["flags"]:
            extra += f"  风格提示 {'、'.join(c['flags'])}"
        print(f"→ 第 {c['index']} 版  {c['score']:.4f}（{LABELS.get(c['label'], '?')}）"
              f"{'✓' if passed else '✗'}  {c['chars']}字  {c['seconds']}s{extra}")

    result = process_text(text, n=args.n, threshold=args.threshold, on_candidate=on_candidate)
    best = result["best"]
    if not best:
        sys.exit("没有拿到有效结果")

    outdir = ROOT / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = outdir / f"{src.stem}-{stamp}.md"
    out_path.write_text(best["text"], encoding="utf-8")

    rows = []
    for c in result["candidates"]:
        if "error" in c:
            rows.append(f"| {c['index']} | 失败 | - | - | - | - | {c['error']} |")
            continue
        rows.append(
            f"| {c['index']} | {c['score']:.4f} | {LABELS.get(c['label'], '?')} | {c['chars']} | "
            f"{c['seconds']}s | {'无' if not c['missing'] else '、'.join(c['missing'])} | "
            f"{'无' if not c['flags'] else '、'.join(c['flags'])} |"
        )

    report = [
        f"# 改写报告：{src.name}",
        "",
        f"- 原文 AI 概率：{result['base_score']:.4f}（{LABELS.get(result['base_label'], '?')}）",
        f"- 采用版本：第 {best['index']} 版，{best['score']:.4f}（{LABELS.get(best['label'], '?')}）",
        f"- 字数：{len(text)} → {best['chars']}",
        f"- 事实缺失：{'无' if not best['missing'] else '、'.join(best['missing'])}",
        f"- 风格提示：{'无' if not best['flags'] else '、'.join(best['flags'])}",
        f"- 结论：{'通过' if result['passed'] else '未通过（建议人工再改几句后重跑）'}",
        "",
        "## 各版本",
        "",
        "| 版本 | AI 概率 | 判定 | 字数 | 耗时 | 缺失事实 | 风格提示 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ] + rows
    report_path = outdir / f"{src.stem}-{stamp}-report.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "file": str(src),
        "chars": len(text),
        "original_score": result["base_score"],
        "best_score": best["score"],
        "best_label": best["label"],
        "pass": result["passed"],
        "candidates": [{k: v for k, v in c.items() if k != "text"} for c in result["candidates"]],
    }
    with io.open(ROOT / "data" / "records.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"\n{'=' * 50}")
    print(f"最佳版本：第 {best['index']} 版  {best['score']:.4f}（{LABELS.get(best['label'], '?')}）")
    print(f"事实核对：{'全部保留' if not best['missing'] else '缺 ' + '、'.join(best['missing'])}")
    if best["flags"]:
        print(f"风格提示：{'、'.join(best['flags'])} —— 建议读一遍再发")
    print(f"结论：{'✅ 通过' if result['passed'] else '⚠️ 未通过，建议手动润色后重跑'}")
    print(f"结果：{out_path}")
    print(f"报告：{report_path}")
    print("=" * 50)


if __name__ == "__main__":
    main()