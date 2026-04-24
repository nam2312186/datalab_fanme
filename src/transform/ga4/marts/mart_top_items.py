from __future__ import annotations

import pandas as pd

from src.config.tenants import get_tenants
from src.connectors.parquet_store import read_parquet
from src.utils.paths import tenant_raw_dir

OUTPUT_TABLE = "top_items_monthly"
OUTPUT_FILENAME = "top_items_monthly.parquet"


def _ensure_numeric(df: pd.DataFrame, columns: list[str], fill_value: float = 0) -> pd.DataFrame:
    for col in columns:
        if col not in df.columns:
            df[col] = fill_value
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(fill_value)
    return df


def build_top_items_monthly() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for tenant in get_tenants():
        path = tenant_raw_dir(tenant.tenant_id) / "items.parquet"
        if not path.exists():
            continue

        items = read_parquet(path)
        if items.empty or "date" not in items.columns:
            continue

        items["date"] = pd.to_datetime(items["date"], errors="coerce")
        items = items[items["date"].notna()].copy()

        if "item_id" not in items.columns:
            items["item_id"] = ""
        if "item_name" not in items.columns:
            items["item_name"] = ""

        items["month"] = items["date"].dt.to_period("M").dt.to_timestamp().dt.date
        items = _ensure_numeric(items, ["items_purchased", "item_revenue", "purchases"], fill_value=0)

        grouped = (
            items.groupby(["tenant_id", "month", "item_id", "item_name"], as_index=False)[
                ["items_purchased", "item_revenue", "purchases"]
            ]
            .sum()
            .sort_values(
                ["tenant_id", "month", "items_purchased", "item_revenue", "item_name"],
                ascending=[True, True, False, False, True],
            )
        )

        grouped["rank_in_month"] = grouped.groupby(["tenant_id", "month"]).cumcount() + 1
        frames.append(grouped)

    if not frames:
        return pd.DataFrame(
            columns=[
                "tenant_id",
                "month",
                "item_id",
                "item_name",
                "items_purchased",
                "item_revenue",
                "purchases",
                "rank_in_month",
            ]
        )

    return pd.concat(frames, ignore_index=True).reset_index(drop=True)