# -*- coding: utf-8 -*-
"""分析器标定脚本：打印样例的逐特征得分，便于调参。"""
import io
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, ".")

from app.analyzer import analyze  # noqa: E402


def main() -> None:
    for name in ("ai", "human"):
        path = f"tests/samples/{name}.txt"
        text = io.open(path, encoding="utf-8").read()
        r = analyze(text)
        print(f"== {name}: {r['score']} （{r['level']['label']}） {r['stats']}")
        for f in r["features"]:
            print(f"   {f['label']:<10} score={f['score']:>3}  w={f['weight']:.2f} "
                  f"contrib={f['contribution']:>5}  {f['detail']}")


if __name__ == "__main__":
    main()