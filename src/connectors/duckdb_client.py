from __future__ import annotations

import duckdb

from src.config.settings import DUCKDB_FILE, ensure_local_dirs


def get_duckdb_connection():
    ensure_local_dirs()
    return duckdb.connect(str(DUCKDB_FILE))
