import pytest

from app.batch import process_file, process_text
from app.quality import negation_drift


def make_gen(outputs):
    it = iter(outputs)
    return lambda text: next(it)


def fake_scorer(text):
    # 用长度做个假分数，方便断言挑选逻辑
    return (round(len(text) / 1000, 4), 0)


def test_picks_lowest_score():
    result = process_text(
        "原文内容",
        n=3,
        gen=make_gen(["短", "这是一段中等长度的改写文本", "这是最长的改写文本内容"]),
        scorer=fake_scorer,
    )
    assert result["best"]["index"] == 1  # "短" 分数最低
    assert result["passed"] is True


def test_skips_candidates_missing_facts():
    # 原文有数字 2024，第 1 版丢了，第 2 版保留
    score_map = {"丢了数字的版本": 0.01, "2024 年这个版本": 0.4}
    scorer = lambda t: (score_map.get(t, 0.9), 0)
    result = process_text(
        "2024 年的数据很重要",
        n=2,
        gen=make_gen(["丢了数字的版本", "2024 年这个版本"]),
        scorer=scorer,
    )
    assert result["best"]["index"] == 2
    assert result["candidates"][0]["missing"] == ["2024"]
    assert result["best"]["missing"] == []


def test_skips_candidates_with_style_flags():
    listed = "1，先这样；2，再那样。"
    good = ("这是一段正常的话，读起来还算顺。\n\n"
            "第二段也写得不长不短，大概二十来个字。\n\n"
            "第三段收个尾，同样保持自然的长度。")
    score_map = {listed: 0.01}
    scorer = lambda t: (score_map.get(t, 0.5), 0)
    result = process_text(
        "原文内容",
        n=2,
        gen=make_gen([listed, good]),
        scorer=scorer,
    )
    assert result["best"]["index"] == 2
    assert "编号列表体" in result["candidates"][0]["flags"]


def test_generation_error_does_not_break_run():
    def gen(text):
        raise RuntimeError("模型炸了")

    result = process_text("原文", n=1, gen=gen, scorer=fake_scorer)
    assert result["best"] is None
    assert result["candidates"][0]["error"].startswith("RuntimeError")


def test_passed_false_when_above_threshold():
    scorer = lambda t: (0.9, 1)
    result = process_text("原文", n=1, gen=lambda t: "改写结果", scorer=scorer)
    assert result["passed"] is False


def test_process_file_reads_and_reports_chars():
    import uuid
    from pathlib import Path

    folder = Path(__file__).resolve().parent / ".testtmp"
    folder.mkdir(exist_ok=True)
    path = folder / f"batch-{uuid.uuid4().hex}.md"
    path.write_text("这是要改写的内容。", encoding="utf-8")
    try:
        result = process_file(path, n=1, gen=lambda t: "改写后的内容。", scorer=fake_scorer)
        assert result["source_chars"] == 9
        assert result["file"].endswith(".md")
    finally:
        path.unlink(missing_ok=True)


def test_empty_text_raises():
    with pytest.raises(ValueError):
        process_text("   ", n=1, gen=lambda t: "x", scorer=fake_scorer)


def test_negation_drift_detects_dropped_not():
    drift = negation_drift("这个方案并不适用于小团队。", "这个方案适用于小团队。")
    assert drift == {"before": 1, "after": 0, "drop": 1}
    assert negation_drift("这个方案不适用。", "这个方案不适用。") is None


def test_pick_avoids_candidate_that_dropped_negation():
    original = "这个方案并不适用于小团队，也不适合短期项目。"
    bad = "这个方案适用于小团队，也适合短期项目。"          # 丢了两个否定词
    good = "这个方案不太适用于小团队，短期项目也不合适。"     # 否定词保留
    score_map = {bad: 0.01, good: 0.2}
    scorer = lambda t: (score_map.get(t, 0.9), 0)

    result = process_text(original, n=2, gen=make_gen([bad, good]), scorer=scorer)
    assert result["candidates"][0]["negation"]["drop"] == 2
    assert result["best"]["index"] == 2