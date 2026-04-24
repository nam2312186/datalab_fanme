from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

from src.connectors.bigquery_client import query_to_dataframe
from src.connectors.parquet_store import write_parquet

logger = logging.getLogger(__name__)


def _project_id() -> str:
    return os.getenv("GCP_PROJECT_ID", "fanme-data-warehouse")


def _dataset_id() -> str:
    return os.getenv("HARAVAN_BQ_DATASET", "haravan_dwh")


def _order_table() -> str:
    return os.getenv("HARAVAN_ORDER_TABLE", "haravan_order")


def _product_table() -> str:
    return os.getenv("HARAVAN_PRODUCT_TABLE", "haravan_product")


def _inventory_table() -> str:
    return os.getenv("HARAVAN_INVENTORY_TABLE", "haravan_inventory")


def _customer_table() -> str:
    return os.getenv("HARAVAN_CUSTOMER_TABLE", "haravan_customer")


def _raw_dir() -> Path:
    base = Path(
        os.getenv(
            "HARAVAN_LOCAL_DATA_DIR",
            os.getenv("GA4_LOCAL_DATA_DIR", "./data"),
        )
    )
    path = base / "raw" / "haravan"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_raw(df: pd.DataFrame, file_stem: str) -> None:
    raw_dir = _raw_dir()
    parquet_path = raw_dir / f"{file_stem}.parquet"
    csv_path = raw_dir / f"{file_stem}.csv"

    write_parquet(df, parquet_path)
    df.to_csv(csv_path, index=False)

    logger.info(
        "Saved raw %s | rows=%s | parquet=%s | csv=%s",
        file_stem,
        len(df),
        parquet_path,
        csv_path,
    )


def _build_order_items_sql() -> str:
    order_fqn = f"`{_project_id()}.{_dataset_id()}.{_order_table()}`"
    product_fqn = f"`{_project_id()}.{_dataset_id()}.{_product_table()}`"
    customer_fqn = f"`{_project_id()}.{_dataset_id()}.{_customer_table()}`"

    return f"""
    WITH order_items AS (
      SELECT
        o.order_id,
        o.order_number,
        o.created_at,
        DATE(o.created_at) AS order_date,
        o.updated_at,
        o.financial_status,
        o.fulfillment_status,
        o.customer_id,
        o.email AS order_email,
        o.source_name,
        o.gateway,
        o.cancelled_at,
        o.cancel_reason,

        li.line_item_id,
        li.product_id,
        li.variant_id,
        li.sku,
        li.title AS line_title,
        li.name AS line_name,
        li.vendor AS line_vendor,
        li.type AS line_type,
        SAFE_CAST(li.quantity AS INT64) AS quantity,
        SAFE_CAST(li.price AS FLOAT64) AS unit_price,
        SAFE_CAST(li.actual_price AS FLOAT64) AS actual_price,
        SAFE_CAST(li.price_original AS FLOAT64) AS price_original,
        SAFE_CAST(li.price_promotion AS FLOAT64) AS price_promotion,
        SAFE_CAST(li.total_discount AS FLOAT64) AS line_discount,
        SAFE_CAST(li.ma_cost_amount AS FLOAT64) AS cost_amount
      FROM {order_fqn} o
      LEFT JOIN UNNEST(o.line_items) li
    ),
    product_flat AS (
      SELECT
        p.product_id,
        p.title AS product_title,
        p.vendor AS product_vendor,
        p.product_type,
        p.tags,
        v.id AS variant_id,
        v.sku AS variant_sku,
        v.title AS product_variant_title
      FROM {product_fqn} p
      LEFT JOIN UNNEST(p.variants) v
    ),
    customer_flat AS (
      SELECT
        customer_id,
        email AS customer_email,
        group_name,
        state AS customer_state,
        orders_count,
        total_spent,
        total_paid
      FROM {customer_fqn}
    ),
    enriched AS (
      SELECT
        oi.*,
        pf.product_title,
        pf.product_vendor,
        pf.product_type,
        pf.tags AS product_tags,
        pf.variant_sku,
        pf.product_variant_title,

        cf.customer_email,
        cf.group_name AS customer_group_name,
        cf.customer_state,
        cf.orders_count AS customer_orders_count,
        cf.total_spent AS customer_total_spent,
        cf.total_paid AS customer_total_paid,

        CONCAT(
          COALESCE(pf.product_vendor, ''), ' ',
          COALESCE(pf.product_title, ''), ' ',
          COALESCE(pf.product_type, ''), ' ',
          COALESCE(pf.tags, ''), ' ',
          COALESCE(oi.line_vendor, ''), ' ',
          COALESCE(oi.line_title, ''), ' ',
          COALESCE(oi.line_name, ''), ' ',
          COALESCE(oi.line_type, '')
        ) AS artist_match_text
      FROM order_items oi
      LEFT JOIN product_flat pf
        ON oi.product_id = pf.product_id
       AND COALESCE(oi.variant_id, -1) = COALESCE(pf.variant_id, -1)
      LEFT JOIN customer_flat cf
        ON oi.customer_id = cf.customer_id
      WHERE oi.line_item_id IS NOT NULL
    ),
    classified AS (
      SELECT
        *,
        CASE
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(product_vendor, '')), r'(jukysan|juky[\\s\\-_]*san)') THEN 'jukysan'
          WHEN REGEXP_CONTAINS(LOWER(artist_match_text), r'(jukysan|juky[\\s\\-_]*san)') THEN 'jukysan'
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(product_vendor, '')), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'anhsangaza'
          WHEN REGEXP_CONTAINS(LOWER(artist_match_text), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'anhsangaza'
          ELSE 'unclassified'
        END AS artist,
        CASE
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(product_vendor, '')), r'(jukysan|juky[\\s\\-_]*san)') THEN 'product_vendor'
          WHEN REGEXP_CONTAINS(LOWER(artist_match_text), r'(jukysan|juky[\\s\\-_]*san)') THEN 'product_or_line_text'
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(product_vendor, '')), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'product_vendor'
          WHEN REGEXP_CONTAINS(LOWER(artist_match_text), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'product_or_line_text'
          ELSE 'unclassified'
        END AS classification_source
      FROM enriched
    )
    SELECT
      order_id,
      order_number,
      created_at,
      order_date,
      updated_at,
      financial_status,
      fulfillment_status,
      customer_id,
      COALESCE(customer_email, order_email) AS customer_email,
      source_name,
      gateway,
      cancelled_at,
      cancel_reason,

      line_item_id,
      product_id,
      variant_id,
      COALESCE(variant_sku, sku) AS sku,
      product_title,
      product_vendor,
      product_type,
      product_tags,
      line_title,
      line_name,
      line_vendor,
      line_type,
      COALESCE(product_title, line_title, line_name, 'Unknown product') AS product_display,

      quantity,
      unit_price,
      actual_price,
      price_original,
      price_promotion,
      COALESCE(line_discount, 0) AS line_discount,
      COALESCE(cost_amount, 0) AS cost_amount,

      SAFE_CAST(quantity AS FLOAT64) * COALESCE(NULLIF(actual_price, 0), unit_price, 0) AS line_gross_revenue,
      SAFE_CAST(quantity AS FLOAT64) * COALESCE(NULLIF(actual_price, 0), unit_price, 0) - COALESCE(line_discount, 0) AS line_net_revenue,

      artist,
      classification_source,

      customer_group_name,
      customer_state,
      customer_orders_count,
      customer_total_spent,
      customer_total_paid
    FROM classified
    ORDER BY order_date, order_id, line_item_id
    """


def _build_inventory_sql() -> str:
    inventory_fqn = f"`{_project_id()}.{_dataset_id()}.{_inventory_table()}`"
    product_fqn = f"`{_project_id()}.{_dataset_id()}.{_product_table()}`"

    return f"""
    WITH product_flat AS (
      SELECT
        p.product_id,
        p.title AS product_title,
        p.vendor AS product_vendor,
        p.product_type,
        p.tags,
        v.id AS variant_id,
        v.sku AS variant_sku,
        v.title AS product_variant_title,
        CONCAT(
          COALESCE(p.vendor, ''), ' ',
          COALESCE(p.title, ''), ' ',
          COALESCE(p.product_type, ''), ' ',
          COALESCE(p.tags, '')
        ) AS artist_match_text
      FROM {product_fqn} p
      LEFT JOIN UNNEST(p.variants) v
    ),
    classified AS (
      SELECT
        i.updated_at,
        i.location_id,
        i.product_id,
        i.variant_id,
        pf.product_title,
        pf.product_vendor,
        pf.product_type,
        pf.tags AS product_tags,
        pf.variant_sku AS sku,
        pf.product_variant_title,
        i.qty_available,
        i.qty_onhand,
        i.qty_commited,
        i.qty_incoming,
        CASE
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(pf.product_vendor, '')), r'(jukysan|juky[\\s\\-_]*san)') THEN 'jukysan'
          WHEN REGEXP_CONTAINS(LOWER(pf.artist_match_text), r'(jukysan|juky[\\s\\-_]*san)') THEN 'jukysan'
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(pf.product_vendor, '')), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'anhsangaza'
          WHEN REGEXP_CONTAINS(LOWER(pf.artist_match_text), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'anhsangaza'
          ELSE 'unclassified'
        END AS artist,
        CASE
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(pf.product_vendor, '')), r'(jukysan|juky[\\s\\-_]*san)') THEN 'product_vendor'
          WHEN REGEXP_CONTAINS(LOWER(pf.artist_match_text), r'(jukysan|juky[\\s\\-_]*san)') THEN 'product_text'
          WHEN REGEXP_CONTAINS(LOWER(COALESCE(pf.product_vendor, '')), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'product_vendor'
          WHEN REGEXP_CONTAINS(LOWER(pf.artist_match_text), r'(anhsangaza|anh[\\s\\-_]*sang[\\s\\-_]*aza|ánh[\\s\\-_]*sáng[\\s\\-_]*aza)') THEN 'product_text'
          ELSE 'unclassified'
        END AS classification_source
      FROM {inventory_fqn} i
      LEFT JOIN product_flat pf
        ON i.product_id = pf.product_id
       AND COALESCE(i.variant_id, -1) = COALESCE(pf.variant_id, -1)
    )
    SELECT
      updated_at,
      location_id,
      product_id,
      variant_id,
      product_title,
      product_vendor,
      product_type,
      product_tags,
      sku,
      product_variant_title,
      qty_available,
      qty_onhand,
      qty_commited,
      qty_incoming,
      artist,
      classification_source
    FROM classified
    ORDER BY updated_at DESC, product_title
    """


def export_haravan_artist_sales() -> None:
    logger.info("Exporting Haravan artist order items from BigQuery...")
    order_items_df = query_to_dataframe(_build_order_items_sql())
    _write_raw(order_items_df, "artist_order_items")

    logger.info("Exporting Haravan artist inventory snapshot from BigQuery...")
    inventory_df = query_to_dataframe(_build_inventory_sql())
    _write_raw(inventory_df, "artist_inventory_snapshot")

    logger.info("Haravan artist raw export done.")