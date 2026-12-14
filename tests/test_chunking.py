import pytest

import app.local as local
from app.chunking import split_chunks


def test_short_text_single_chunk():
    text = "这是一段短文本。" * 5
    assert split_chunks(text, 800) == [text.strip()]


def test_splits_on_paragraph_boundaries():
    paras = ["第一段" + "内容" * 60, "第二段" + "内容" * 60, "第三段" + "内容" * 60]
    chunks = split_chunks("\n\n".join(paras), 200)
    assert all(len(c) <= 200 for c in chunks)
    assert sum(len(c) for c in chunks) >= sum(len(p) for p in paras) * 0.9


def test_long_paragraph_splits_on_sentences():
    text = "。".join(["这是一个句子，用来凑长度" * 3] * 20) + "。"
    chunks = split_chunks(text, 200)
    assert len(chunks) > 1
    assert all(len(c) <= 220 for c in chunks)
    assert all(c.endswith("。") for c in chunks[:-1])


def test_empty_text():
    assert split_chunks("") == []


def test_generate_chunks_long_text(monkeypatch):
    calls = []

    def fake_one(text, **kw):
        calls.append(text)
        return f"[改写]{len(text)}"

    monkeypatch.setattr(local, "_generate_one", fake_one)
    long_text = "\n\n".join(["段落" + "字" * 400] * 3)
    out = local.generate(long_text)
    assert len(calls) >= 2
    assert out.count("[改写]") == len(calls)


def test_generate_single_chunk_no_split(monkeypatch):
    monkeypatch.setattr(local, "_generate_one", lambda text, **kw: "改写结果")
    assert local.generate("短文本") == "改写结果"