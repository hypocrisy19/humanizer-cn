import io
from pathlib import Path

from app.analyzer import analyze
from app.rules import apply_rules

SAMPLES = Path(__file__).parent / "samples"


def load(name: str) -> str:
    return io.open(SAMPLES / name, encoding="utf-8").read()


def test_removes_leading_connectives():
    out, applied = apply_rules(load("ai.txt"), 0.6)
    for word in ("首先，", "其次，", "综上所述，", "值得注意的是，"):
        assert word not in out
    assert applied.get("connectives", 0) >= 4


def test_keeps_numbers_and_dates():
    src = "据统计，2024年用户规模达到10.5亿，同比增长 23%。"
    out, _ = apply_rules(src, 1.0)
    assert "2024" in out
    assert "10.5" in out
    assert "23%" in out


def test_keeps_quoted_text():
    src = "他说：“我们不会再等了。”这句话后来被反复引用。因此，事情就此定调。"
    out, _ = apply_rules(src, 1.0)
    assert "“我们不会再等了。”" in out


def test_strength_zero_is_noop():
    src = load("ai.txt")
    out, applied = apply_rules(src, 0.0)
    assert applied == {}
    assert out == src.strip()


def test_lower_ai_score_after_rewrite():
    src = load("ai.txt")
    out, _ = apply_rules(src, 0.6)
    assert analyze(out)["score"] < analyze(src)["score"] - 15


def test_high_strength_splits_paragraphs():
    src = load("ai.txt")
    out, applied = apply_rules(src, 1.0)
    assert out.count("\n\n") >= src.count("\n\n")
    assert applied.get("paragraphs", 0) >= 1 or src.count("。") < 5


def test_buzzword_translated():
    out, _ = apply_rules("我们要打造闭环，做好赋能，形成抓手。", 1.0)
    assert "闭环" not in out
    assert "赋能" not in out


def test_whitelist_terms_survive_rewrite():
    src = "我们的抓手是闭环，要赋能一线，进一步沉淀方法论。"
    out, _ = apply_rules(src, 1.0, whitelist=["抓手", "赋能", "方法论"])
    assert "抓手" in out
    assert "赋能" in out
    assert "方法论" in out
    assert "闭环" not in out  # 没进白名单，照常翻译


def test_whitelist_does_not_break_text():
    src = "先看数据：2024 年复购率 37%，然后我们复盘。"
    out, _ = apply_rules(src, 1.0, whitelist=["复购率"])
    assert "复购率 37%" in out or "复购率37%" in out
    assert "2024" in out


def test_no_double_punctuation():
    out, _ = apply_rules(load("ai.txt"), 1.0)
    assert "，，" not in out
    assert "，。" not in out
    assert "。，" not in out


def test_llm_retries_when_whitelist_lost(monkeypatch):
    from app.llm import LLMClient

    client = LLMClient({"base_url": "http://127.0.0.1:9/v1", "api_key": "k", "model": "m"})
    calls: list[str] = []

    def fake_chat(messages, temperature=None, timeout=180):
        calls.append(messages[-1]["content"])
        if len(calls) == 1:
            return "改写稿，术语丢了"
        if len(calls) == 2:
            return "改写稿，保留了 短视频用户规模"
        return "精修稿，保留了 短视频用户规模"

    monkeypatch.setattr(client, "chat", fake_chat)
    out, missing = client.rewrite("原文里有短视频用户规模这个词", 0.6,
                                  whitelist=["短视频用户规模"])
    assert "短视频用户规模" in out
    assert missing == []
    assert len(calls) == 3  # 改写 → 补写 → 精修


def test_llm_drops_polish_that_loses_whitelist(monkeypatch):
    from app.llm import LLMClient

    client = LLMClient({"base_url": "http://127.0.0.1:9/v1", "api_key": "k", "model": "m"})
    calls: list[str] = []

    def fake_chat(messages, temperature=None, timeout=180):
        calls.append(messages[-1]["content"])
        if len(calls) == 1:
            return "改写稿，保留了 短视频用户规模"
        return "精修稿，把术语改没了"

    monkeypatch.setattr(client, "chat", fake_chat)
    out, missing = client.rewrite("原文里有短视频用户规模", 0.7,
                                  whitelist=["短视频用户规模"])
    assert "短视频用户规模" in out
    assert out == "改写稿，保留了 短视频用户规模"
    assert missing == []