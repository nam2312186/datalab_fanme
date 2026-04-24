from __future__ import annotations

from pathlib import Path

from src.config.settings import MART_DIR, RAW_DIR


def tenant_raw_dir(tenant_id: str) -> Path:
    path = RAW_DIR / tenant_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def tenant_mart_dir() -> Path:
    MART_DIR.mkdir(parents=True, exist_ok=True)
    return MART_DIR
