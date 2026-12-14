import io
from pathlib import Path

from app.analyzer import analyze

SAMPLES = Path(__file__).parent / "samples"


def load(name: str) -> str:
    return io.open(SAMPLES / name, encoding="utf-8").read()


def test_ai_sample_scores_higher_than_human():
    ai = analyze(load("ai.txt"))["score"]
    human = analyze(load("human.txt"))["score"]
    assert ai >= 60, f"AI 样例只拿到 {ai} 分"
    assert human <= 35, f"人类样例竟然拿到 {human} 分"
    assert ai - human >= 30


def test_empty_text():
    r = analyze("   ")
    assert r["score"] == 0
    assert r["level"]["key"] == "empty"


def test_features_have_weights_summing_to_one():
    r = analyze(load("ai.txt"))
    assert len(r["features"]) == 10
    assert abs(sum(f["weight"] for f in r["features"]) - 1.0) < 1e-9


def test_sorted_by_contribution():
    feats = analyze(load("ai.txt"))["features"]
    contribs = [f["contribution"] for f in feats]
    assert contribs == sorted(contribs, reverse=True)


def test_human_markers_lower_score():
    base = "人工智能技术极大地提升了生产效率，为企业节省了大量成本，推动了行业的发展。"
    plain = analyze(base)["score"]
    with_markers = analyze(base + "说实话，我后来试了一下，其实没那么神。")["score"]
    assert with_markers < plain