# -*- coding: utf-8 -*-
"""批量生成 eval 样稿的 B（规则）/ C（混合）版本。

用法：python tools/gen_eval.py
产出：eval/out/01_B.txt … 10_C.txt + eval/out/summary.json
"""
import io
import json
import re
import sys
from pathlib import Path

import httpx

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "eval" / "样稿10篇.md"
OUT = ROOT / "eval" / "out"
BASE = "http://127.0.0.1:8848"


def parse_samples(text: str) -> list[dict]:
    blocks = re.split(r"\n##\s+", text)
    items = []
    for block in blocks[1:]:
        lines = block.splitlines()
        head = lines[0].strip()
        m = re.match(r"(\d+)\s*·\s*([^|]+)\|\s*(.+)", head)
        if not m:
            continue
        idx, topic, title = m.group(1), m.group(2).strip(), m.group(3).strip()
        body = "\n".join(lines[1:]).strip()
        body = re.split(r"\n---", body)[0].strip()
        items.append({"id": idx, "topic": topic, "title": title, "text": body})
    return items


def main() -> None:
    samples = parse_samples(io.open(SRC, encoding="utf-8").read())
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"解析到 {len(samples)} 篇\n")

    rows = []
    with httpx.Client(base_url=BASE, timeout=300) as c:
        for s in samples:
            row = {"id": s["id"], "topic": s["topic"], "title": s["title"],
                   "chars": len(s["text"])}

            b = c.post("/api/rewrite", json={"text": s["text"], "engine": "rule",
                                             "strength": 0.8}).json()
            (OUT / f"{s['id']}_A.txt").write_text(s["text"], encoding="utf-8")
            (OUT / f"{s['id']}_B.txt").write_text(b["text"], encoding="utf-8")
            row["A_score"] = b["before"]["score"]
            row["B_score"] = b["after"]["score"]

            cc = c.post("/api/rewrite", json={"text": s["text"], "engine": "hybrid",
                                              "strength": 0.65}).json()
            (OUT / f"{s['id']}_C.txt").write_text(cc["text"], encoding="utf-8")
            row["C_score"] = cc["after"]["score"]
            row["C_ms"] = cc["elapsed_ms"]
            rows.append(row)
            print(f"{s['id']} {s['title'][:12]:<14} A={row['A_score']:>2} "
                  f"B={row['B_score']:>2} C={row['C_score']:>2}  {cc['elapsed_ms']}ms", flush=True)

    (OUT / "summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写入 {OUT}")


if __name__ == "__main__":
    main()