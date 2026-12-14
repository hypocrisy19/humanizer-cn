# -*- coding: utf-8 -*-
"""批量改写：丢一个文件夹进来，逐篇改写、打分、质检，最后出一份总表。

用法：
    python tools/batch.py 稿件目录
    python tools/batch.py 稿件目录 --n 2 --limit 5          # 先试 5 篇
    python tools/batch.py 稿件目录 --resume                  # 跳过已处理的

前提：本地 llama-server 已启动（tools\\start_llama.bat）。
输出：output/batch/<文件名>.md + results.jsonl + summary.md / summary.csv
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app import local  # noqa: E402
from app.batch import DEFAULT_THRESHOLD, process_file  # noqa: E402

LABELS = {0: "人工", 1: "AI", 2: "疑似"}


def collect(folder: Path, pattern: str, limit: int | None) -> list[Path]:
    files: list[Path] = []
    for pat in pattern.split(","):
        files.extend(sorted(folder.glob(pat.strip())))
    files = [f for f in files if f.is_file()]
    return files[:limit] if limit else files


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="放稿件的文件夹")
    ap.add_argument("--n", type=int, default=2, help="每篇生成几版，默认 2")
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    ap.add_argument("--pattern", default="*.md,*.txt")
    ap.add_argument("--limit", type=int, default=None, help="只处理前 N 篇，方便试跑")
    ap.add_argument("--outdir", default="output/batch")
    ap.add_argument("--resume", action="store_true", help="跳过已有记录的稿子")
    args = ap.parse_args()

    folder = Path(args.folder)
    if not folder.exists():
        sys.exit(f"文件夹不存在：{folder}")

    if not local.server_up():
        sys.exit("本地模型服务没启动，先双击 tools\\start_llama.bat（等 30 秒）再跑")

    files = collect(folder, args.pattern, args.limit)
    if not files:
        sys.exit(f"{folder} 里没找到 {args.pattern}")

    outdir = ROOT / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)
    results_path = outdir / "results.jsonl"

    done: set[str] = set()
    if args.resume and results_path.exists():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["file"])
            except (KeyError, json.JSONDecodeError):
                continue

    todo = [f for f in files if str(f) not in done]
    print(f"共 {len(files)} 篇，待处理 {len(todo)} 篇"
          + (f"（跳过已完成 {len(files) - len(todo)} 篇）" if done else ""))

    rows = []
    started_all = time.time()
    for idx, path in enumerate(todo, 1):
        print(f"\n[{idx}/{len(todo)}] {path.name}")
        t0 = time.time()
        try:
            result = process_file(path, n=args.n, threshold=args.threshold)
        except Exception as exc:
            print(f"  失败：{type(exc).__name__}: {str(exc)[:120]}")
            rows.append({"file": path.name, "error": str(exc)[:120]})
            continue

        best = result["best"]
        if not best:
            print("  没有可用版本")
            rows.append({"file": path.name, "error": "无可用版本"})
            continue

        out_path = outdir / f"{path.stem}.md"
        out_path.write_text(best["text"], encoding="utf-8")

        for c in result["candidates"]:
            if "text" in c:
                flag = "✓" if result["passed"] else "✗"
                print(f"  第{c['index']}版 {c['score']:.4f} {LABELS.get(c['label'], '?')} {flag} "
                      f"{c['seconds']}s"
                      + (f" 缺{c['missing']}" if c["missing"] else "")
                      + (f" 否定词{c['negation']['before']}→{c['negation']['after']}"
                         if c.get("negation") else "")
                      + (f" 风格{c['flags']}" if c["flags"] else ""))
            else:
                print(f"  第{c['index']}版 失败：{c.get('error')}")

        row = {
            "file": path.name,
            "chars": result["source_chars"],
            "base_score": result["base_score"],
            "score": best["score"],
            "label": LABELS.get(best["label"], "?"),
            "passed": result["passed"],
            "missing": best["missing"],
            "flags": best["flags"],
            "seconds": round(time.time() - t0, 1),
            "output": str(out_path.relative_to(ROOT)),
        }
        rows.append(row)
        with io.open(results_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({**row, "time": datetime.now().isoformat(timespec="seconds")},
                                ensure_ascii=False) + "\n")

    total_min = (time.time() - started_all) / 60
    ok = [r for r in rows if r.get("passed")]
    print(f"\n完成 {len(rows)} 篇，通过 {len(ok)} 篇，总耗时 {total_min:.1f} 分钟")
    print(f"结果目录：{outdir}")
    if rows:
        write_summary(outdir, rows, total_min)


def write_summary(outdir: Path, rows: list[dict], total_min: float) -> None:
    header = ["文件", "字数", "原文分", "最佳分", "判定", "通过", "缺失事实", "风格提示", "耗时(s)"]
    md = ["# 批量改写汇总", "",
          f"- 时间：{datetime.now():%Y-%m-%d %H:%M}",
          f"- 篇数：{len(rows)}，通过 {sum(1 for r in rows if r.get('passed'))}",
          f"- 总耗时：{total_min:.1f} 分钟", "",
          "| " + " | ".join(header) + " |",
          "| " + " | ".join(["---"] * len(header)) + " |"]

    for r in rows:
        if r.get("error"):
            md.append(f"| {r['file']} | - | - | - | - | ❌ | {r['error']} | - | - |")
            continue
        md.append("| {file} | {chars} | {base:.4f} | {score:.4f} | {label} | {passed} | "
                  "{missing} | {flags} | {seconds} |".format(
                      file=r["file"], chars=r["chars"], base=r["base_score"],
                      score=r["score"], label=r["label"],
                      passed="✅" if r["passed"] else "❌",
                      missing="、".join(r["missing"]) or "无",
                      flags="、".join(r["flags"]) or "无",
                      seconds=r["seconds"]))
    (outdir / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    with io.open(outdir / "summary.csv", "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for r in rows:
            if r.get("error"):
                writer.writerow([r["file"], "", "", "", "", "失败", r["error"], "", ""])
                continue
            writer.writerow([r["file"], r["chars"], f"{r['base_score']:.4f}", f"{r['score']:.4f}",
                             r["label"], "通过" if r["passed"] else "未通过",
                             "、".join(r["missing"]), "、".join(r["flags"]), r["seconds"]])


if __name__ == "__main__":
    main()