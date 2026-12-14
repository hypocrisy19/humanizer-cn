"""改写历史：本地 SQLite 存储，可回溯、可复用。

设计取舍
--------
- 每次成功改写自动落库，不弹「是否保存」，自己用时少一步操作；
- 只存文本、分数和规则命中，前后分析结果一并缓存，打开历史不必重算；
- 最多保留 MAX_RECORDS 条，超出自动淘汰最旧的。
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR
from .diffutil import diff_blocks
from .pipeline import ENGINE_LABELS
from .rules import describe

HISTORY_DB = DATA_DIR / "history.db"
MAX_RECORDS = 200

_MD_MARKS = re.compile(r"[#>*`_~]+")
_SPACES = re.compile(r"\s+")


def clean_preview(text: str, limit: int = 90) -> str:
    """历史列表里的小预览：去掉 Markdown 标记、压平空白。"""
    flat = _SPACES.sub(" ", _MD_MARKS.sub("", text or "")).strip()
    return flat[:limit]

SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT    NOT NULL,
    engine        TEXT    NOT NULL,
    strength      REAL    NOT NULL,
    before_score  INTEGER NOT NULL,
    after_score   INTEGER NOT NULL,
    chars         INTEGER NOT NULL,
    original      TEXT    NOT NULL,
    rewritten     TEXT    NOT NULL,
    before_json   TEXT    NOT NULL,
    after_json    TEXT    NOT NULL,
    applied_json  TEXT    NOT NULL,
    notes_json    TEXT    NOT NULL,
    elapsed_ms    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_created ON history(created_at DESC);
"""


@contextmanager
def _db(path: Path | None = None):
    target = path or HISTORY_DB
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def save_result(result: dict) -> int:
    """把一次改写结果写入历史，返回记录 id。"""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with _db() as conn:
        cur = conn.execute(
            """INSERT INTO history
               (created_at, engine, strength, before_score, after_score, chars,
                original, rewritten, before_json, after_json, applied_json, notes_json, elapsed_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                now,
                result.get("engine", "unknown"),
                float(result.get("strength", 0)),
                int(result["before"]["score"]),
                int(result["after"]["score"]),
                len(result.get("original", "")),
                result.get("original", ""),
                result.get("text", ""),
                json.dumps(result["before"], ensure_ascii=False),
                json.dumps(result["after"], ensure_ascii=False),
                json.dumps(result.get("applied", {}), ensure_ascii=False),
                json.dumps(result.get("notes", []), ensure_ascii=False),
                int(result.get("elapsed_ms", 0)),
            ),
        )
        rid = int(cur.lastrowid)
        conn.execute(
            "DELETE FROM history WHERE id NOT IN "
            "(SELECT id FROM history ORDER BY id DESC LIMIT ?)",
            (MAX_RECORDS,),
        )
    return rid


def list_records(limit: int = 50, offset: int = 0) -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            """SELECT id, created_at, engine, strength, before_score, after_score, chars,
                      substr(rewritten, 1, 90) AS preview
               FROM history ORDER BY id DESC LIMIT ? OFFSET ?""",
            (max(1, min(limit, 200)), max(0, offset)),
        ).fetchall()
    items = []
    for row in rows:
        items.append({
            "id": row["id"],
            "created_at": row["created_at"],
            "engine": row["engine"],
            "engine_label": ENGINE_LABELS.get(row["engine"], row["engine"]),
            "strength": row["strength"],
            "before_score": row["before_score"],
            "after_score": row["after_score"],
            "chars": row["chars"],
            "preview": clean_preview(row["preview"]),
        })
    return items


def count_records() -> int:
    with _db() as conn:
        return int(conn.execute("SELECT COUNT(*) AS n FROM history").fetchone()["n"])


def get_record(record_id: int) -> dict | None:
    with _db() as conn:
        row = conn.execute("SELECT * FROM history WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        return None
    before = json.loads(row["before_json"])
    after = json.loads(row["after_json"])
    applied = json.loads(row["applied_json"])
    notes = json.loads(row["notes_json"])
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "original": row["original"],
        "text": row["rewritten"],
        "engine": row["engine"],
        "engine_label": ENGINE_LABELS.get(row["engine"], row["engine"]),
        "requested_engine": row["engine"],
        "strength": row["strength"],
        "before": before,
        "after": after,
        "delta": before["score"] - after["score"],
        "applied": applied,
        "applied_labels": describe(applied),
        "notes": notes,
        "elapsed_ms": row["elapsed_ms"],
        "diff": diff_blocks(row["original"], row["rewritten"]),
        "from_history": True,
    }


def delete_record(record_id: int) -> bool:
    with _db() as conn:
        cur = conn.execute("DELETE FROM history WHERE id = ?", (record_id,))
        return cur.rowcount > 0


def clear_history() -> int:
    with _db() as conn:
        cur = conn.execute("DELETE FROM history")
        return cur.rowcount