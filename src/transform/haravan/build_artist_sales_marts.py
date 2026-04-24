from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

from src.connectors.parquet_store import read_parquet, write_parquet


def _base_data_dir() -> Path:
    return Path(
        os.getenv(
            "HARAVAN_LOCAL_DATA_DIR",
            os.getenv("GA4_LOCAL_DATA_DIR", "./data"),
        )
    )


def _raw_dir() -> Path:
    return _base_data_dir() / "raw" / "haravan"


def _mart_dir() -> Path:
    path = _base_data_dir() / "mart" / "haravan"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _duckdb_file() -> Path:
    return Path(
        os.getenv(
            "HARAVAN_DUCKDB_FILE",
            os.getenv("GA4_DUCKDB_FILE", str(_base_data_dir() / "duckdb" / "ga4_dashboard.duckdb")),
        )
    )


def _write_duckdb_table(df: pd.DataFrame, table_name: str) -> None:
    db_path = _duckdb_file()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = duckdb.connect(str(db_path))
    try:
        conn.register("tmp_df", df)
        conn.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM tmp_df")
        conn.unregister("tmp_df")
    finally:
        conn.close()


def _normalize_order_items(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    out = df.copy()
    out["created_at"] = pd.to_datetime(out["created_at"], errors="coerce")
    out["updated_at"] = pd.to_datetime(out["updated_at"], errors="coerce")
    out["order_date"] = pd.to_datetime(out["order_date"], errors="coerce").dt.date
    out["cancelled_at"] = pd.to_datetime(out.get("cancelled_at"), errors="coerce")

    numeric_cols = [
        "quantity",
        "unit_price",
        "actual_price",
        "price_original",
        "price_promotion",
        "line_discount",
        "cost_amount",
        "line_gross_revenue",
        "line_net_revenue",
        "customer_orders_count",
        "customer_total_spent",
        "customer_total_paid",
    ]
    for col in numeric_cols:
        if col not in out.columns:
            out[col] = 0
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    for col in [
        "financial_status",
        "fulfillment_status",
        "artist",
        "classification_source",
        "product_display",
        "cancel_reason",
    ]:
        if col not in out.columns:
            out[col] = ""
        out[col] = out[col].fillna("").astype(str)

    out["is_paid"] = out["financial_status"].str.lower().str.contains("paid", na=False)
    out["is_cancelled"] = (
        out["cancelled_at"].notna()
        | out["cancel_reason"].fillna("").astype(str).ne("")
        | out["financial_status"].str.lower().isin(["voided", "cancelled", "canceled"])
    )

    return out


def _normalize_inventory(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    out = df.copy()
    out["updated_at"] = pd.to_datetime(out["updated_at"], errors="coerce")

    numeric_cols = ["qty_available", "qty_onhand", "qty_commited", "qty_incoming"]
    for col in numeric_cols:
        if col not in out.columns:
            out[col] = 0
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    for col in ["artist", "classification_source", "product_title", "sku"]:
        if col not in out.columns:
            out[col] = ""
        out[col] = out[col].fillna("").astype(str)

    return out


def build_haravan_artist_sales_marts() -> None:
    raw_order_items_path = _raw_dir() / "artist_order_items.parquet"
    raw_inventory_path = _raw_dir() / "artist_inventory_snapshot.parquet"

    if not raw_order_items_path.exists():
        raise FileNotFoundError(f"Missing raw file: {raw_order_items_path}")

    order_items = _normalize_order_items(read_parquet(raw_order_items_path))
    inventory = _normalize_inventory(read_parquet(raw_inventory_path)) if raw_inventory_path.exists() else pd.DataFrame()

    classified_items = order_items[order_items["artist"].isin(["jukysan", "anhsangaza"])].copy()

    sales_daily = (
        classified_items.groupby(["artist", "order_date"], as_index=False)
        .agg(
            total_revenue=("line_net_revenue", "sum"),
            gross_revenue=("line_gross_revenue", "sum"),
            total_orders=("order_id", "nunique"),
            total_line_items=("line_item_id", "nunique"),
            items_sold=("quantity", "sum"),
            paid_orders=("is_paid", "sum"),
            cancelled_orders=("is_cancelled", "sum"),
            unique_buyers=("customer_id", "nunique"),
        )
        .sort_values(["artist", "order_date"])
        .reset_index(drop=True)
    )
    sales_daily["aov"] = sales_daily["total_revenue"] / sales_daily["total_orders"].replace(0, pd.NA)

    top_products = (
        classified_items.groupby(["artist", "product_display"], as_index=False)
        .agg(
            total_revenue=("line_net_revenue", "sum"),
            items_sold=("quantity", "sum"),
            total_orders=("order_id", "nunique"),
        )
        .sort_values(["artist", "items_sold", "total_revenue"], ascending=[True, False, False])
        .reset_index(drop=True)
    )

    order_status_daily = (
        classified_items.groupby(["artist", "order_date", "financial_status", "fulfillment_status"], as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            total_revenue=("line_net_revenue", "sum"),
        )
        .sort_values(["artist", "order_date", "total_orders"], ascending=[True, True, False])
        .reset_index(drop=True)
    )

    inventory_artist = pd.DataFrame()
    if not inventory.empty:
        inventory_artist = (
            inventory[inventory["artist"].isin(["jukysan", "anhsangaza"])]
            .groupby(["artist", "product_title", "sku"], as_index=False)
            .agg(
                qty_available=("qty_available", "sum"),
                qty_onhand=("qty_onhand", "sum"),
                qty_commited=("qty_commited", "sum"),
                qty_incoming=("qty_incoming", "sum"),
                updated_at=("updated_at", "max"),
            )
            .sort_values(["artist", "qty_available"], ascending=[True, False])
            .reset_index(drop=True)
        )

    customer_sales = (
        classified_items.groupby(["artist", "customer_id", "customer_email"], as_index=False)
        .agg(
            total_revenue=("line_net_revenue", "sum"),
            total_orders=("order_id", "nunique"),
            items_sold=("quantity", "sum"),
            last_order_date=("order_date", "max"),
        )
        .sort_values(["artist", "total_revenue"], ascending=[True, False])
        .reset_index(drop=True)
    )

    mart_dir = _mart_dir()
    outputs = {
        "artist_order_items_fact": classified_items,
        "artist_sales_daily": sales_daily,
        "artist_top_products": top_products,
        "artist_order_status_daily": order_status_daily,
        "artist_inventory_snapshot": inventory_artist,
        "artist_customer_sales": customer_sales,
    }

    for table_name, df in outputs.items():
        write_parquet(df, mart_dir / f"{table_name}.parquet")
        _write_duckdb_table(df, table_name)