from __future__ import annotations

import pandas as pd

from src.config.tenants import get_tenants
from src.connectors.parquet_store import read_parquet
from src.utils.paths import tenant_raw_dir

OUTPUT_TABLE = "tenant_engagement_daily"
OUTPUT_FILENAME = "tenant_engagement_daily.parquet"


def _ensure_numeric(df: pd.DataFrame, columns: list[str], fill_value: float = 0) -> pd.DataFrame:
    for col in columns:
        if col not in df.columns:
            df[col] = fill_value
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(fill_value)
    return df


def build_engagement_daily() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for tenant in get_tenants():
        daily_path = tenant_raw_dir(tenant.tenant_id) / "daily_summary.parquet"
        pages_path = tenant_raw_dir(tenant.tenant_id) / "pages.parquet"

        if not daily_path.exists():
            continue

        daily = read_parquet(daily_path)
        if daily.empty or "date" not in daily.columns:
            continue

        daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
        daily = daily[daily["date"].notna()].copy()
        daily = _ensure_numeric(daily, ["screen_page_views", "engaged_sessions", "event_count", "engagement_rate"], fill_value=0)

        page_detail = pd.DataFrame(columns=["tenant_id", "date", "top_page_path", "top_page_views"])
        if pages_path.exists():
            pages = read_parquet(pages_path)
            if not pages.empty and "date" in pages.columns:
                pages["date"] = pd.to_datetime(pages["date"], errors="coerce")
                pages = pages[pages["date"].notna()].copy()

                if "page_path" not in pages.columns:
                    pages["page_path"] = ""

                pages = _ensure_numeric(pages, ["screen_page_views"], fill_value=0)

                ranked = (
                    pages.sort_values(
                        ["tenant_id", "date", "screen_page_views", "page_path"],
                        ascending=[True, True, False, True],
                    )
                    .groupby(["tenant_id", "date"], as_index=False)
                    .first()[["tenant_id", "date", "page_path", "screen_page_views"]]
                    .rename(columns={"page_path": "top_page_path", "screen_page_views": "top_page_views"})
                )
                page_detail = ranked

        engagement = daily[
            ["tenant_id", "date", "screen_page_views", "engaged_sessions", "event_count", "engagement_rate"]
        ].copy()
        engagement = engagement.merge(page_detail, on=["tenant_id", "date"], how="left")

        engagement["month"] = engagement["date"].dt.to_period("M").dt.to_timestamp().dt.date
        engagement["date"] = engagement["date"].dt.date

        frames.append(engagement)

    if not frames:
        return pd.DataFrame(
            columns=[
                "tenant_id",
                "date",
                "month",
                "screen_page_views",
                "engaged_sessions",
                "event_count",
                "engagement_rate",
                "top_page_path",
                "top_page_views",
            ]
        )

    return pd.concat(frames, ignore_index=True).sort_values(["tenant_id", "date"]).reset_index(drop=True)