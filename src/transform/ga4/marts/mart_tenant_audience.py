from __future__ import annotations

import pandas as pd

from src.config.tenants import get_tenants
from src.connectors.parquet_store import read_parquet
from src.utils.paths import tenant_raw_dir

OUTPUT_TABLE = "tenant_audience_daily"
OUTPUT_FILENAME = "tenant_audience_daily.parquet"


def _ensure_numeric(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for col in columns:
        if col not in df.columns:
            df[col] = pd.NA
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def build_audience_daily() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for tenant in get_tenants():
        path = tenant_raw_dir(tenant.tenant_id) / "daily_summary.parquet"
        if not path.exists():
            continue

        df = read_parquet(path)
        if df.empty or "date" not in df.columns:
            continue

        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df[df["date"].notna()].copy()

        df = _ensure_numeric(
            df,
            [
                "engaged_sessions",
                "active_users",
                "screen_page_views",
                "total_users",
                "sessions",
                "average_session_duration",
                "new_users",
                "event_count",
                "engagement_rate",
                "key_events",
                "total_revenue",
            ],
        )

        df["month"] = df["date"].dt.to_period("M").dt.to_timestamp().dt.date
        df["date"] = df["date"].dt.date

        frames.append(df)

    if not frames:
        return pd.DataFrame(
            columns=[
                "tenant_id",
                "date",
                "month",
                "active_users",
                "new_users",
                "total_users",
                "sessions",
                "engaged_sessions",
                "screen_page_views",
                "average_session_duration",
                "event_count",
                "engagement_rate",
                "key_events",
                "total_revenue",
            ]
        )

    result = pd.concat(frames, ignore_index=True)
    result = result.sort_values(["tenant_id", "date"]).reset_index(drop=True)
    return result