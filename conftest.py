import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True, scope="session")
def _isolate_history():
    """整场测试都别碰真实的 data/history.db。"""
    import app.history as history

    folder = ROOT / "tests" / ".testtmp"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "history-tests.db"
    previous = history.HISTORY_DB
    history.HISTORY_DB = target
    yield
    history.HISTORY_DB = previous
    for suffix in ("", "-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)


@pytest.fixture
def config_path():
    """工作区内的临时配置文件路径（系统 temp 目录在沙箱下不可扫描）。"""
    folder = ROOT / "tests" / ".testtmp"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"config-{uuid.uuid4().hex}.json"
    yield path
    path.unlink(missing_ok=True)


@pytest.fixture
def db_path(monkeypatch):
    """工作区内的临时历史库；同时替换 app.history.HISTORY_DB。"""
    import app.history as history

    folder = ROOT / "tests" / ".testtmp"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"history-{uuid.uuid4().hex}.db"
    monkeypatch.setattr(history, "HISTORY_DB", path)
    yield path
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)