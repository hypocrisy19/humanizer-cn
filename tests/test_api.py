from fastapi.testclient import TestClient

import app.config as config
from app.main import app

client = TestClient(app)

AI_TEXT = (
    "在当今社会，远程办公正在以前所未有的速度普及。首先，它极大地降低了通勤成本。"
    "其次，它为企业节省了大量办公租金。此外，远程办公还提升了员工的自主性。"
    "值得注意的是，它同样带来了沟通效率下降的问题。因此，企业需要在灵活与协作之间取得平衡。"
    "综上所述，远程办公既是机遇也是挑战。"
)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_index_page():
    r = client.get("/")
    assert r.status_code == 200
    assert "人味工坊" in r.text


def test_analyze():
    r = client.post("/api/analyze", json={"text": AI_TEXT})
    assert r.status_code == 200
    body = r.json()
    assert body["score"] > 50
    assert len(body["features"]) == 10


def test_analyze_empty():
    r = client.post("/api/analyze", json={"text": "  "})
    assert r.status_code == 400


def test_rewrite_with_rules():
    r = client.post("/api/rewrite", json={"text": AI_TEXT, "engine": "rule", "strength": 0.6})
    assert r.status_code == 200
    body = r.json()
    assert body["after"]["score"] < body["before"]["score"]
    assert "首先" not in body["text"]
    assert body["diff"]
    assert body["engine"] == "rule"


def test_rewrite_llm_without_config(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    r = client2.post("/api/rewrite", json={"text": AI_TEXT, "engine": "llm", "strength": 0.6})
    assert r.status_code == 400
    assert "未配置" in r.json()["detail"]


def test_hybrid_falls_back_to_rules(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    r = client2.post("/api/rewrite", json={"text": AI_TEXT, "engine": "hybrid", "strength": 0.6})
    assert r.status_code == 200
    body = r.json()
    assert body["engine"] == "rule"
    assert any("回退" in n for n in body["notes"])


def test_config_roundtrip(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    r = client2.put("/api/config", json={"base_url": "http://127.0.0.1:11434/v1", "model": "qwen2.5:1.5b"})
    assert r.status_code == 200
    cfg = r.json()
    assert cfg["base_url"] == "http://127.0.0.1:11434/v1"
    assert cfg["api_key"] == ""
    got = client2.get("/api/config").json()
    assert got["model"] == "qwen2.5:1.5b"


def test_whitelist_roundtrip_and_applied(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    r = client2.put("/api/config", json={"whitelist": ["赋能", "抓手"]})
    assert r.status_code == 200
    assert r.json()["whitelist"] == ["赋能", "抓手"]

    text = "首先，我们要用抓手赋能一线，形成闭环。"
    res = client2.post("/api/rewrite", json={"text": text, "engine": "rule", "strength": 1.0})
    assert res.status_code == 200
    out = res.json()["text"]
    assert "赋能" in out and "抓手" in out
    assert "闭环" not in out


def test_providers_presets():
    r = client.get("/api/providers")
    assert r.status_code == 200
    items = r.json()["items"]
    assert any(p["id"] == "qwen" for p in items)
    assert all({"id", "name", "base_url", "model"} <= set(p) for p in items)


def test_models_without_base_url(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    r = client2.post("/api/models", json={})
    assert r.status_code == 400
    assert "Base URL" in r.json()["detail"]


def test_polish_toggle_roundtrip(monkeypatch, config_path):
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client2 = TestClient(app)
    assert client2.get("/api/config").json()["polish"] is False

    r = client2.put("/api/config", json={"polish": True})
    assert r.status_code == 200
    assert r.json()["polish"] is True
    assert client2.get("/api/config").json()["polish"] is True


def test_pipeline_passes_polish_flag():
    from app.pipeline import rewrite as run

    class FakeClient:
        configured = True
        model = "fake"

        def __init__(self):
            self.kwargs = None

        def rewrite(self, text, strength=0.6, whitelist=None, polish=True):
            self.kwargs = {"polish": polish, "whitelist": whitelist}
            return "这是改写后的句子。它更短。也好读。", []

    fake = FakeClient()
    res = run("在当今社会，人工智能正在快速发展。首先，它提升了效率。其次，它改变了生活。",
              engine="llm", strength=0.6, client=fake, polish=False)
    assert fake.kwargs == {"polish": False, "whitelist": None}
    assert any("精修已关闭" in n for n in res["notes"])


def test_unknown_engine():
    r = client.post("/api/rewrite", json={"text": AI_TEXT, "engine": "magic", "strength": 0.6})
    assert r.status_code == 400