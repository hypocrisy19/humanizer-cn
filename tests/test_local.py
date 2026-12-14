from fastapi.testclient import TestClient

import app.local as local
from app.main import app
from app.quality import LIST_RE, missing_facts, style_flags

client = TestClient(app)


def test_missing_facts_detects_lost_numbers():
    original = "2024 年用户 10.4 亿，增长 3.2%。"
    good = "2024 年，用户有 10.4 亿，涨了 3.2%。"
    bad = "用户涨了不少。"
    assert missing_facts(original, good) == []
    assert set(missing_facts(original, bad)) == {"2024", "10.4", "3.2%"}


def test_missing_facts_checks_quotes():
    original = "他说：“别急，明天再说。”然后就走了。"
    assert missing_facts(original, "他说别急，明天再说，然后就走了。") == ["“别急，明天再说。”"]


def test_style_flags_list_and_short_sentences():
    assert "编号列表体" in style_flags("1，先这样；2，再那样。")
    assert any("过碎" in f for f in style_flags("好。行。对。可以。"))


def test_style_flags_enumeration():
    assert "三段式枚举" in style_flags("一是流程更顺，二是成本更低，三是响应更快。")
    assert "三段式枚举" not in style_flags("流程顺了不少，成本也降了一点。")


def test_style_flags_clean_text():
    text = (
        "上周三晚上我在便利店排队，前面那位大叔刷了三次都没成功。\n\n"
        "店员叹了口气说又卡了，我这才注意到自己很久没带钱包出门。\n\n"
        "后来他掏出一张皱巴巴的五十块钱，买了包烟，还顺便给我垫了一瓶水。"
    )
    assert style_flags(text) == []


def test_build_prompt_uses_required_format():
    prompt = local.build_prompt("原文示例")
    assert prompt.endswith("### Rewritten:\n\n")
    assert "原文示例" in prompt
    assert prompt.startswith("Rewrite the text below")


def test_local_status_reports_down(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: False)
    body = client.get("/api/local/status").json()
    assert body["up"] is False


def test_local_stream_rejects_when_server_down(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: False)
    r = client.post("/api/local/stream", json={"text": "一段文字。", "n": 1})
    assert r.status_code == 400
    assert "启动" in r.json()["detail"]


def test_local_stream_success(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: True)
    monkeypatch.setattr(local, "generate", lambda text, **k: "改写后的正文。第二句在这里。")
    monkeypatch.setattr(local, "score", lambda text, **k: (0.08, 0))

    r = client.post("/api/local/stream", json={"text": "这是原文，2024 年有 10 个数据。", "n": 2})
    assert r.status_code == 200
    body = r.text
    assert '"type": "candidate"' in body
    assert '"type": "done"' in body
    assert '"best"' in body
    assert body.count('"type": "candidate"') == 2


def test_local_stream_flags_missing_facts(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: True)
    monkeypatch.setattr(local, "generate", lambda text, **k: "改写后把数字弄丢了。")
    monkeypatch.setattr(local, "score", lambda text, **k: (0.2, 2))

    r = client.post("/api/local/stream", json={"text": "2024 年有 10 个数据。", "n": 1})
    assert '"2024"' in r.text  # 缺失事实出现在事件里
    assert '"type": "candidate"' in r.text


def test_local_save_writes_history(monkeypatch, db_path, config_path):
    import app.config as config

    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    c = TestClient(app)

    original = "在当今社会，远程办公正在普及。首先，它降低了成本。其次，它提升了效率。"
    rewrite = "远程办公这几年铺得快。通勤省了，效率也还行。"
    r = c.post("/api/local/save", json={
        "original": original, "text": rewrite,
        "score": 0.047, "seconds": 88.5, "index": 2,
    })
    assert r.status_code == 200
    rid = r.json()["id"]

    detail = c.get(f"/api/history/{rid}").json()
    assert detail["engine"] == "local"
    assert detail["engine_label"] == "本地 12B（人味改写）"
    assert detail["text"] == rewrite
    assert detail["original"] == original
    assert any("朱雀" in n for n in detail["notes"])
    assert detail["diff"]


def test_local_save_rejects_empty():
    r = client.post("/api/local/save", json={"original": "", "text": "x"})
    assert r.status_code == 400