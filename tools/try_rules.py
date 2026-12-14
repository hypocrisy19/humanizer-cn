# -*- coding: utf-8 -*-
"""规则引擎自测：对样例跑一遍，输出改写结果、规则命中与前后评分。"""
import io
import sys

sys.path.insert(0, ".")
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from app.analyzer import analyze  # noqa: E402
from app.rules import apply_rules, describe  # noqa: E402


def main() -> None:
    text = io.open("tests/samples/ai.txt", encoding="utf-8").read()
    before = analyze(text)
    for strength in (0.35, 0.6, 1.0):
        new, applied = apply_rules(text, strength)
        after = analyze(new)
        print(f"\n### 强度 {strength}: {before['score']} → {after['score']}")
        print("规则:", "；".join(describe(applied)) or "无")
        print(new)


if __name__ == "__main__":
    main()