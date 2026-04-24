from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_DATA_DIR = Path(os.getenv("GA4_LOCAL_DATA_DIR", BASE_DIR / "data")).resolve()
RAW_DIR = LOCAL_DATA_DIR / "raw" / "ga4"
MART_DIR = LOCAL_DATA_DIR / "mart" / "ga4"
DUCKDB_FILE = Path(os.getenv("GA4_DUCKDB_FILE", LOCAL_DATA_DIR / "duckdb" / "ga4_dashboard.duckdb")).resolve()

GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "fanme-data-warehouse")
BQ_DATASET = os.getenv("BQ_DATASET", "google_analytics_v4_dwh_v2")
BQ_LOCATION = os.getenv("BQ_LOCATION", "asia-southeast1")

STREAMLIT_AUTO_REFRESH_MS = int(os.getenv("STREAMLIT_AUTO_REFRESH_MS", "3600000"))
STREAMLIT_CACHE_TTL_SECONDS = int(os.getenv("STREAMLIT_CACHE_TTL_SECONDS", "3600"))


def ensure_local_dirs() -> None:
    for path in [
        RAW_DIR,
        MART_DIR,
        DUCKDB_FILE.parent,
    ]:
        path.mkdir(parents=True, exist_ok=True)
