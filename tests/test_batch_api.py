from fastapi.testclient import TestClient

import app.local as local
import app.main as main_module
from app.main import app

client = TestClient(app)


def fake_process_text(text, n=2, threshold=0.5, **kwargs):
    return {
        "original": text,
        "base_score": 0.9999,
        "base_label": 1,
        "candidates": [{"index": 1, "text": "改写后的" + text[:10], "chars": 10,
                        "score": 0.05, "label": 0, "missing": [], "flags": [],
                        "seconds": 1.0}],
        "best": {"index": 1, "text": "改写后的" + text[:10], "chars": 10,
                 "score": 0.05, "label": 0, "missing": [], "flags": [], "seconds": 1.0},
        "passed": True,
        "threshold": threshold,
    }


def test_batch_requires_files():
    r = client.post("/api/batch/stream", json={"files": []})
    assert r.status_code == 400


def test_batch_requires_server(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: False)
    r = client.post("/api/batch/stream", json={"files": [{"name": "a.md", "text": "内容"}]})
    assert r.status_code == 400
    assert "启动" in r.json()["detail"]


def test_batch_streams_results(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: True)
    monkeypatch.setattr(main_module, "process_text", fake_process_text)

    payload = {"files": [{"name": "a.md", "text": "第一篇文章内容"},
                         {"name": "b.md", "text": "第二篇文章内容"}],
               "n": 1}
    r = client.post("/api/batch/stream", json=payload)
    assert r.status_code == 200
    body = r.text
    assert '"type": "start"' in body
    assert body.count('"type": "file"') >= 2
    assert '"type": "done"' in body
    assert '"passed": 2' in body


def test_batch_skips_empty_file(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: True)
    monkeypatch.setattr(main_module, "process_text", fake_process_text)
    r = client.post("/api/batch/stream",
                    json={"files": [{"name": "empty.md", "text": "   "}], "n": 1})
    assert r.status_code == 200
    assert "空文件" in r.text


def test_batch_rejects_too_many(monkeypatch):
    monkeypatch.setattr(local, "server_up", lambda *a, **k: True)
    files = [{"name": f"f{i}.md", "text": "x"} for i in range(61)]
    r = client.post("/api/batch/stream", json={"files": files, "n": 1})
    assert r.status_code == 400