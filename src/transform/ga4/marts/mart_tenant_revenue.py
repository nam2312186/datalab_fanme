from __future__ import annotations

import pandas as pd

from src.config.tenants import get_tenants
from src.connectors.parquet_store import read_parquet
from src.utils.paths import tenant_raw_dir

OUTPUT_TABLE = "tenant_revenue_daily"
OUTPUT_FILENAME = "tenant_revenue_daily.parquet"


def _ensure_numeric(df: pd.DataFrame, columns: list[str], fill_value: float = 0) -> pd.DataFrame:
    for col in columns:
        if col not in df.columns:
            df[col] = fill_value
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(fill_value)
    return df


def build_revenue_daily() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for tenant in get_tenants():
        daily_path = tenant_raw_dir(tenant.tenant_id) / "daily_summary.parquet"
        events_path = tenant_raw_dir(tenant.tenant_id) / "events.parquet"
        items_path = tenant_raw_dir(tenant.tenant_id) / "items.parquet"

        if not daily_path.exists():
            continue

        daily = read_parquet(daily_path)
        if daily.empty or "date" not in daily.columns:
            continue

        daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
        daily = daily[daily["date"].notna()].copy()
        daily = _ensure_numeric(daily, ["total_revenue"], fill_value=0.0)

        purchase_events = pd.DataFrame(columns=["tenant_id", "date", "purchase_event_count"])
        if events_path.exists():
            events = read_parquet(events_path)
            if not events.empty and "date" in events.columns:
                events["date"] = pd.to_datetime(events["date"], errors="coerce")
                events = events[events["date"].notna()].copy()

                if "event_name" not in events.columns:
                    events["event_name"] = ""

                events = _ensure_numeric(events, ["event_count"], fill_value=0)

                purchase_events = (
                    events[events["event_name"].astype(str).str.lower() == "purchase"]
                    .groupby(["tenant_id", "date"], as_index=False)["event_count"]
                    .sum()
                    .rename(columns={"event_count": "purchase_event_count"})
                )

        item_metrics = pd.DataFrame(columns=["tenant_id", "date", "items_purchased", "item_revenue", "purchases"])
        if items_path.exists():
            items = read_parquet(items_path)
            if not items.empty and "date" in items.columns:
                items["date"] = pd.to_datetime(items["date"], errors="coerce")
                items = items[items["date"].notna()].copy()
                items = _ensure_numeric(items, ["items_purchased", "item_revenue", "purchases"], fill_value=0)

                item_metrics = (
                    items.groupby(["tenant_id", "date"], as_index=False)[["items_purchased", "item_revenue", "purchases"]]
                    .sum()
                )

        revenue = daily[["tenant_id", "date", "total_revenue"]].copy()
        revenue = revenue.merge(purchase_events, on=["tenant_id", "date"], how="left")
        revenue = revenue.merge(item_metrics, on=["tenant_id", "date"], how="left")

        revenue = _ensure_numeric(
            revenue,
            ["purchase_event_count", "items_purchased", "item_revenue", "purchases"],
            fill_value=0,
        )

        revenue["month"] = revenue["date"].dt.to_period("M").dt.to_timestamp().dt.date
        revenue["date"] = revenue["date"].dt.date

        frames.append(revenue)

    if not frames:
        return pd.DataFrame(
            columns=[
                "tenant_id",
                "date",
                "month",
                "total_revenue",
                "purchase_event_count",
                "items_purchased",
                "item_revenue",
                "purchases",
            ]
        )

    return pd.concat(frames, ignore_index=True).sort_values(["tenant_id", "date"]).reset_index(drop=True)