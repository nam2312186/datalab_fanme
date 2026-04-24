from __future__ import annotations

import os
from typing import List

from google.cloud import bigquery


def _project_id() -> str:
    return os.getenv("REPORTING_GCP_PROJECT_ID", os.getenv("GCP_PROJECT_ID", "fanme-data-warehouse"))


def _dataset_id() -> str:
    return os.getenv("REPORTING_BQ_DATASET", "fanme_admin_reporting")


def _location() -> str | None:
    return os.getenv("BQ_LOCATION")


def _ga4_project_id() -> str:
    return os.getenv("GA4_SOURCE_PROJECT_ID", _project_id())


def _ga4_dataset_id() -> str:
    return os.getenv("GA4_SOURCE_DATASET", "google_analytics_v4_dwh_v2")


def _haravan_dataset_id() -> str:
    return os.getenv("HARAVAN_BQ_DATASET", "haravan_dwh")


def _order_table() -> str:
    return os.getenv("HARAVAN_ORDER_TABLE", "haravan_order")


def _product_table() -> str:
    return os.getenv("HARAVAN_PRODUCT_TABLE", "haravan_product")


def _customer_table() -> str:
    return os.getenv("HARAVAN_CUSTOMER_TABLE", "haravan_customer")


def _active_artists() -> List[str]:
    raw = os.getenv("ACTIVE_ARTISTS", "jukysan,anhsangaza")
    return [x.strip() for x in raw.split(",") if x.strip()]


def _ga4_master_table(artist: str) -> str:
    env_name = f"GA4_MASTER_TABLE_{artist.upper()}"
    table_name = os.getenv(env_name, "").strip()
    if not table_name:
        raise ValueError(f"Missing env {env_name}")
    return table_name


def _ensure_dataset(client: bigquery.Client) -> None:
    dataset = bigquery.Dataset(f"{_project_id()}.{_dataset_id()}")
    if _location():
        dataset.location = _location()
    client.create_dataset(dataset, exists_ok=True)


def _run_sql(client: bigquery.Client, sql: str) -> None:
    client.query(sql).result()


def _sql_quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _tenant_filter_sql(column_name: str = "tenant_id") -> str:
    artists = _active_artists()
    if not artists:
        raise ValueError("ACTIVE_ARTISTS is empty")
    return f"{column_name} IN ({', '.join(_sql_quote(x) for x in artists)})"


def _ga4_union_sql() -> str:
    parts = []
    for artist in _active_artists():
        table_name = _ga4_master_table(artist)
        parts.append(
            f"""
            SELECT
              '{artist}' AS tenant_id,
              *
            FROM `{_ga4_project_id()}.{_ga4_dataset_id()}.{table_name}`
            """
        )
    return "\nUNION ALL\n".join(parts)


def _create_tenant_audience_daily_sql() -> str:
    src_sql = _ga4_union_sql()
    return f"""
    CREATE OR REPLACE TABLE `{_project_id()}.{_dataset_id()}.tenant_audience_daily`
    PARTITION BY date
    CLUSTER BY tenant_id AS
    WITH src AS (
      {src_sql}
    )
    SELECT
      tenant_id,
      DATE(date) AS date,
      DATE_TRUNC(DATE(date), MONTH) AS month,
      COALESCE(
        CAST(daily_metrics.activeUsers AS FLOAT64),
        (SELECT MAX(CAST(e.totalUsers AS FLOAT64)) FROM UNNEST(events) e),
        0
      ) AS active_users,
      COALESCE(
        CAST(daily_metrics.newUsers AS FLOAT64),
        (
          SELECT SUM(CAST(e.eventCount AS FLOAT64))
          FROM UNNEST(events) e
          WHERE LOWER(e.eventName) IN ('first_open', 'first_visit', 'sign_up', 'join_artist_page')
        ),
        0
      ) AS new_users,
      COALESCE(
        CAST(daily_metrics.totalUsers AS FLOAT64),
        (SELECT MAX(CAST(e.totalUsers AS FLOAT64)) FROM UNNEST(events) e),
        0
      ) AS total_users,
      COALESCE(CAST(daily_metrics.sessions AS FLOAT64), 0) AS sessions,
      COALESCE(CAST(daily_metrics.engagedSessions AS FLOAT64), 0) AS engaged_sessions,
      COALESCE(
        CAST(daily_metrics.screenPageViews AS FLOAT64),
        (SELECT SUM(CAST(p.screenPageViews AS FLOAT64)) FROM UNNEST(pages) p),
        0
      ) AS screen_page_views,
      COALESCE(CAST(daily_metrics.averageSessionDuration AS FLOAT64), 0) AS average_session_duration,
      COALESCE(
        CAST(daily_metrics.eventCount AS FLOAT64),
        (SELECT SUM(CAST(e.eventCount AS FLOAT64)) FROM UNNEST(events) e),
        0
      ) AS event_count,
      COALESCE(CAST(daily_metrics.engagementRate AS FLOAT64), 0) AS engagement_rate,
      COALESCE(CAST(daily_metrics.keyEvents AS FLOAT64), 0) AS key_events,
      COALESCE(
        CAST(daily_metrics.totalRevenue AS FLOAT64),
        (
          SELECT SUM(CAST(e.totalRevenue AS FLOAT64))
          FROM UNNEST(events) e
          WHERE LOWER(e.eventName) = 'purchase'
        ),
        0
      ) AS total_revenue
    FROM src
    """


def _create_tenant_engagement_daily_sql() -> str:
    src_sql = _ga4_union_sql()
    return f"""
    CREATE OR REPLACE TABLE `{_project_id()}.{_dataset_id()}.tenant_engagement_daily`
    PARTITION BY date
    CLUSTER BY tenant_id AS
    WITH src AS (
      {src_sql}
    ),
    page_top AS (
      SELECT
        tenant_id,
        DATE(date) AS date,
        COALESCE(p.unifiedPagePathScreen, '(not set)') AS top_page_path,
        CAST(p.screenPageViews AS FLOAT64) AS top_page_views,
        ROW_NUMBER() OVER (
          PARTITION BY tenant_id, DATE(date)
          ORDER BY CAST(p.screenPageViews AS FLOAT64) DESC, COALESCE(p.unifiedPagePathScreen, '(not set)')
        ) AS rn
      FROM src, UNNEST(pages) p
    )
    SELECT
      s.tenant_id,
      DATE(s.date) AS date,
      DATE_TRUNC(DATE(s.date), MONTH) AS month,
      COALESCE(
        CAST(s.daily_metrics.screenPageViews AS FLOAT64),
        (SELECT SUM(CAST(p.screenPageViews AS FLOAT64)) FROM UNNEST(s.pages) p),
        0
      ) AS screen_page_views,
      COALESCE(CAST(s.daily_metrics.engagedSessions AS FLOAT64), 0) AS engaged_sessions,
      COALESCE(
        CAST(s.daily_metrics.eventCount AS FLOAT64),
        (SELECT SUM(CAST(e.eventCount AS FLOAT64)) FROM UNNEST(s.events) e),
        0
      ) AS event_count,
      COALESCE(CAST(s.daily_metrics.engagementRate AS FLOAT64), 0) AS engagement_rate,
      pt.top_page_path,
      COALESCE(pt.top_page_views, 0) AS top_page_views
    FROM src s
    LEFT JOIN (
      SELECT tenant_id, date, top_page_path, top_page_views
      FROM page_top
      WHERE rn = 1
    ) pt
      ON s.tenant_id = pt.tenant_id
     AND DATE(s.date) = pt.date
    """


def _sales_base_cte() -> str:
    project = _project_id()
    haravan_dataset = _haravan_dataset_id()
    order_fqn = f"`{project}.{haravan_dataset}.{_order_table()}`"
    product_fqn = f"`{project}.{haravan_dataset}.{_product_table()}`"
    customer_fqn = f"`{project}.{haravan_dataset}.{_customer_table()}`"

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
        email AS customer_email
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
        END AS tenant_id,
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
      tenant_id,
      order_id,
      order_number,
      created_at,
      order_date,
      DATE_TRUNC(order_date, MONTH) AS month,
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
      LOWER(COALESCE(financial_status, '')) LIKE '%paid%' AS is_paid,
      (
        cancelled_at IS NOT NULL
        OR COALESCE(cancel_reason, '') != ''
        OR LOWER(COALESCE(financial_status, '')) IN ('voided', 'cancelled', 'canceled')
      ) AS is_cancelled,
      classification_source
    FROM classified
    WHERE {_tenant_filter_sql("tenant_id")}
    """


def _create_tenant_sales_order_items_sql() -> str:
    cte = _sales_base_cte()
    return f"""
    CREATE OR REPLACE TABLE `{_project_id()}.{_dataset_id()}.tenant_sales_order_items`
    PARTITION BY order_date
    CLUSTER BY tenant_id, order_id AS
    {cte}
    """


def _create_tenant_sales_daily_sql() -> str:
    return f"""
    CREATE OR REPLACE TABLE `{_project_id()}.{_dataset_id()}.tenant_sales_daily`
    PARTITION BY date
    CLUSTER BY tenant_id AS
    SELECT
      tenant_id,
      order_date AS date,
      DATE_TRUNC(order_date, MONTH) AS month,
      SUM(CASE WHEN NOT is_cancelled THEN line_net_revenue ELSE 0 END) AS total_revenue,
      SUM(CASE WHEN NOT is_cancelled THEN line_gross_revenue ELSE 0 END) AS gross_revenue,
      COUNT(DISTINCT CASE WHEN NOT is_cancelled THEN order_id END) AS total_orders,
      SUM(CASE WHEN NOT is_cancelled THEN quantity ELSE 0 END) AS items_sold,
      COUNT(DISTINCT CASE WHEN NOT is_cancelled THEN customer_id END) AS unique_buyers,
      COUNT(DISTINCT CASE WHEN is_paid AND NOT is_cancelled THEN order_id END) AS paid_orders
    FROM `{_project_id()}.{_dataset_id()}.tenant_sales_order_items`
    GROUP BY 1, 2, 3
    """


def _create_tenant_top_items_monthly_sql() -> str:
    return f"""
    CREATE OR REPLACE TABLE `{_project_id()}.{_dataset_id()}.tenant_top_items_monthly`
    PARTITION BY month
    CLUSTER BY tenant_id AS
    WITH agg AS (
      SELECT
        tenant_id,
        DATE_TRUNC(order_date, MONTH) AS month,
        product_display,
        SUM(CASE WHEN NOT is_cancelled THEN quantity ELSE 0 END) AS items_sold,
        SUM(CASE WHEN NOT is_cancelled THEN line_net_revenue ELSE 0 END) AS total_revenue,
        COUNT(DISTINCT CASE WHEN NOT is_cancelled THEN order_id END) AS total_orders
      FROM `{_project_id()}.{_dataset_id()}.tenant_sales_order_items`
      GROUP BY 1, 2, 3
    )
    SELECT
      *,
      ROW_NUMBER() OVER (
        PARTITION BY tenant_id, month
        ORDER BY items_sold DESC, total_revenue DESC, product_display
      ) AS rank_in_month
    FROM agg
    """


def build_admin_reporting_dataset() -> None:
    client = bigquery.Client(project=_project_id())
    _ensure_dataset(client)

    statements = [
        _create_tenant_audience_daily_sql(),
        _create_tenant_engagement_daily_sql(),
        _create_tenant_sales_order_items_sql(),
        _create_tenant_sales_daily_sql(),
        _create_tenant_top_items_monthly_sql(),
    ]

    for sql in statements:
        _run_sql(client, sql)