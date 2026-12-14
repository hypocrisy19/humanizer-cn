import json

import app.history as history
from app.pipeline import rewrite as run_rewrite


def _result():
    return run_rewrite(
        "在当今社会，远程办公正在以前所未有的速度普及。首先，它极大地降低了通勤成本。"
        "其次，它为企业节省了大量租金。综上所述，远程办公既是机遇也是挑战。",
        engine="rule",
        strength=0.8,
    )


def test_save_and_list(db_path):
    res = _result()
    rid = history.save_result(res)
    assert rid > 0

    items = history.list_records()
    assert len(items) == 1
    assert items[0]["id"] == rid
    assert items[0]["before_score"] == res["before"]["score"]
    assert items[0]["after_score"] == res["after"]["score"]
    assert items[0]["chars"] == len(res["original"])


def test_get_record_roundtrip(db_path):
    res = _result()
    rid = history.save_result(res)
    got = history.get_record(rid)

    assert got is not None
    assert got["text"] == res["text"]
    assert got["original"] == res["original"]
    assert got["delta"] == res["before"]["score"] - res["after"]["score"]
    assert got["diff"]
    assert got["from_history"] is True
    assert got["applied_labels"]


def test_delete_and_clear(db_path):
    id1 = history.save_result(_result())
    id2 = history.save_result(_result())
    assert history.count_records() == 2

    assert history.delete_record(id1) is True
    assert history.delete_record(id1) is False
    assert history.count_records() == 1

    assert history.clear_history() == 1
    assert history.count_records() == 0
    assert history.get_record(id2) is None


def test_trim_keeps_latest(db_path, monkeypatch):
    monkeypatch.setattr(history, "MAX_RECORDS", 3)
    ids = [history.save_result(_result()) for _ in range(5)]
    remaining = [item["id"] for item in history.list_records()]
    assert remaining == sorted(ids, reverse=True)[:3]


def test_api_history_flow(monkeypatch, db_path, config_path):
    from fastapi.testclient import TestClient

    import app.config as config
    from app.main import app

    monkeypatch.setattr(config, "CONFIG_PATH", config_path)
    client = TestClient(app)

    text = "在当今社会，远程办公正在普及。首先，它降低了成本。其次，它提升了效率。"
    res = client.post("/api/rewrite", json={"text": text, "engine": "rule", "strength": 0.8})
    assert res.status_code == 200
    rid = res.json()["id"]
    assert rid

    listed = client.get("/api/history").json()
    assert listed["total"] >= 1
    assert listed["items"][0]["id"] == rid

    detail = client.get(f"/api/history/{rid}").json()
    assert detail["text"] == res.json()["text"]
    assert detail["diff"]

    assert client.delete(f"/api/history/{rid}").status_code == 200
    assert client.get(f"/api/history/{rid}").status_code == 404
    assert client.delete(f"/api/history/{rid}").status_code == 404


def test_preview_strips_markdown():
    assert history.clean_preview("### 1. 项目说明\n\n首先 **这里** 是内容") == "1. 项目说明 首先 这里 是内容"
    assert history.clean_preview("") == ""
    assert len(history.clean_preview("很长的文本" * 40, limit=20)) == 20