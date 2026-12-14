"""运行配置：默认值 < data/config.json < 环境变量。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULTS: dict = {
    "base_url": "",
    "api_key": "",
    "model": "",
    "temperature": 0.9,
    "whitelist": [],
    "polish": False,
}

_lock = Lock()


def _read_file() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    cfg.update({k: v for k, v in _read_file().items() if v is not None})
    env_map = {
        "base_url": ("HUMANIZER_BASE_URL", "OPENAI_BASE_URL"),
        "api_key": ("HUMANIZER_API_KEY", "OPENAI_API_KEY"),
        "model": ("HUMANIZER_MODEL", "OPENAI_MODEL"),
    }
    for key, names in env_map.items():
        for name in names:
            val = os.getenv(name)
            if val:
                cfg[key] = val
                break
    return cfg


def save_config(patch: dict) -> dict:
    with _lock:
        cfg = dict(DEFAULTS)
        cfg.update(_read_file())
        for key, val in patch.items():
            if key in DEFAULTS and val is not None:
                cfg[key] = val
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return load_config()


def public_config(cfg: dict | None = None) -> dict:
    cfg = dict(cfg or load_config())
    key = cfg.get("api_key") or ""
    cfg["api_key"] = ""
    cfg["api_key_set"] = bool(key)
    cfg["api_key_hint"] = ("****" + key[-4:]) if len(key) >= 8 else ("****" if key else "")
    if not isinstance(cfg.get("whitelist"), list):
        cfg["whitelist"] = []
    return cfg