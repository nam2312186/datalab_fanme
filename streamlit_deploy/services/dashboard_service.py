from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from streamlit_deploy.services.bq_reader import run_bq_query, table_fqn
from streamlit_deploy.services.common import scope_tenants


@dataclass
class OverviewResult:
    current_month: str | None
    previous_month: str | None
    values: dict[str, Any]


def _sql_quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _tenant_filter(scope: str, column: str = "tenant_id") -> str:
    tenants = scope_tenants(scope)
    return f"{column} IN ({', '.join(_sql_quote(x) for x in tenants)})"


def _growth(current: float, previous: float) -> float | None:
    if previous in (0, 0.0, None) or pd.isna(previous):
        return None
    return ((current - previous) / previous) * 100.0


def get_audience_overview(scope: str) -> OverviewResult:
    sql = f"""
    WITH base AS (
      SELECT *
      FROM {table_fqn("tenant_audience_daily")}
      WHERE {_tenant_filter(scope)}
    ),
    m AS (
      SELECT MAX(month) AS current_month FROM base
    ),
    curr AS (
      SELECT * FROM base WHERE month = (SELECT current_month FROM m)
    ),
    prev AS (
      SELECT * FROM base WHERE month = DATE_SUB((SELECT current_month FROM m), INTERVAL 1 MONTH)
    )
    SELECT
      (SELECT current_month FROM m) AS current_month,
      DATE_SUB((SELECT current_month FROM m), INTERVAL 1 MONTH) AS previous_month,
      (SELECT COALESCE(SUM(new_users), 0) FROM base) AS total_users,
      (SELECT COALESCE(SUM(new_users), 0) FROM curr) AS new_users_this_month,
      (SELECT COALESCE(SUM(new_users), 0) FROM prev) AS new_users_prev_month,
      (
        SELECT COALESCE(SUM(max_active_users), 0)
        FROM (
          SELECT tenant_id, MAX(active_users) AS max_active_users
          FROM curr
          GROUP BY tenant_id
        )
      ) AS mau
    """
    df = run_bq_query(sql)
    if df.empty:
        return OverviewResult(
            None,
            None,
            {
                "total_users": 0.0,
                "new_users_this_month": 0.0,
                "new_users_growth_pct": None,
                "mau": 0.0,
            },
        )

    row = df.iloc[0]
    current_month = pd.to_datetime(row["current_month"], errors="coerce")
    previous_month = pd.to_datetime(row["previous_month"], errors="coerce")
    current = float(row["new_users_this_month"] or 0)
    prev = float(row["new_users_prev_month"] or 0)

    return OverviewResult(
        current_month=current_month.strftime("%Y-%m") if not pd.isna(current_month) else None,
        previous_month=previous_month.strftime("%Y-%m") if not pd.isna(previous_month) else None,
        values={
            "total_users": float(row["total_users"] or 0),
            "new_users_this_month": current,
            "new_users_growth_pct": _growth(current, prev),
            "mau": float(row["mau"] or 0),
        },
    )


def get_revenue_overview(scope: str) -> OverviewResult:
    sql = f"""
    WITH base AS (
      SELECT *
      FROM {table_fqn("tenant_sales_daily")}
      WHERE {_tenant_filter(scope)}
    ),
    m AS (
      SELECT DATE_TRUNC(CURRENT_DATE(), MONTH) AS current_month
    ),
    curr AS (
      SELECT * FROM base WHERE month = (SELECT current_month FROM m)
    ),
    prev AS (
      SELECT * FROM base WHERE month = DATE_SUB((SELECT current_month FROM m), INTERVAL 1 MONTH)
    ),
    top_item AS (
      SELECT product_display, items_sold
      FROM {table_fqn("tenant_top_items_monthly")}
      WHERE {_tenant_filter(scope)}
        AND month = (SELECT current_month FROM m)
      ORDER BY items_sold DESC, total_revenue DESC, product_display
      LIMIT 1
    )
    SELECT
      (SELECT current_month FROM m) AS current_month,
      DATE_SUB((SELECT current_month FROM m), INTERVAL 1 MONTH) AS previous_month,
      (SELECT COALESCE(SUM(total_revenue), 0) FROM base) AS total_revenue_all_time,
      (SELECT COALESCE(SUM(total_revenue), 0) FROM curr) AS revenue_this_month,
      (SELECT COALESCE(SUM(total_revenue), 0) FROM prev) AS revenue_prev_month,
      (SELECT COALESCE(SUM(total_orders), 0) FROM curr) AS total_orders_this_month,
      (SELECT product_display FROM top_item LIMIT 1) AS top_selling_item,
      (SELECT items_sold FROM top_item LIMIT 1) AS top_selling_item_qty
    """
    df = run_bq_query(sql)
    if df.empty:
        return OverviewResult(
            None,
            None,
            {
                "total_revenue_all_time": 0.0,
                "revenue_this_month": 0.0,
                "revenue_growth_pct": None,
                "total_orders_this_month": 0.0,
                "top_selling_item": None,
            "top_selling_item_qty": 0.0,
            },
        )

    row = df.iloc[0]
    current_month = pd.to_datetime(row["current_month"], errors="coerce")
    previous_month = pd.to_datetime(row["previous_month"], errors="coerce")
    current = float(row["revenue_this_month"] or 0)
    prev = float(row["revenue_prev_month"] or 0)
    top_selling_item = row["top_selling_item"] if pd.notna(row["top_selling_item"]) else None
    top_selling_item_qty = float(row["top_selling_item_qty"]) if pd.notna(row["top_selling_item_qty"]) else 0.0

    return OverviewResult(
        current_month=current_month.strftime("%Y-%m") if not pd.isna(current_month) else None,
        previous_month=previous_month.strftime("%Y-%m") if not pd.isna(previous_month) else None,
        values={
            "total_revenue_all_time": float(row["total_revenue_all_time"] or 0),
            "revenue_this_month": current,
            "revenue_growth_pct": _growth(current, prev),
            "total_orders_this_month": float(row["total_orders_this_month"] or 0),
        "top_selling_item": top_selling_item,
        "top_selling_item_qty": top_selling_item_qty,
        },
    )


def get_engagement_overview(scope: str) -> OverviewResult:
    sql = f"""
    WITH base AS (
      SELECT *
      FROM {table_fqn("tenant_engagement_daily")}
      WHERE {_tenant_filter(scope)}
    ),
    m AS (
      SELECT MAX(month) AS current_month FROM base
    ),
    curr AS (
      SELECT * FROM base WHERE month = (SELECT current_month FROM m)
    )
    SELECT
      (SELECT current_month FROM m) AS current_month,
      (SELECT COALESCE(SUM(screen_page_views), 0) FROM curr) AS total_page_views_this_month
    """
    df = run_bq_query(sql)
    if df.empty:
        return OverviewResult(None, None, {"total_page_views_this_month": 0.0})

    row = df.iloc[0]
    current_month = pd.to_datetime(row["current_month"], errors="coerce")

    return OverviewResult(
        current_month=current_month.strftime("%Y-%m") if not pd.isna(current_month) else None,
        previous_month=None,
        values={"total_page_views_this_month": float(row["total_page_views_this_month"] or 0)},
    )


def load_audience_daily(scope: str, start_date: str, end_date: str) -> pd.DataFrame:
    sql = f"""
    SELECT
      date,
      tenant_id,
      active_users,
      new_users,
      total_users,
      sessions,
      engaged_sessions,
      screen_page_views
    FROM {table_fqn("tenant_audience_daily")}
    WHERE {_tenant_filter(scope)}
      AND date BETWEEN DATE({_sql_quote(start_date)}) AND DATE({_sql_quote(end_date)})
    ORDER BY date, tenant_id
    """
    return run_bq_query(sql)


def load_engagement_daily(scope: str, start_date: str, end_date: str) -> pd.DataFrame:
    sql = f"""
    SELECT
      date,
      tenant_id,
      screen_page_views,
      engaged_sessions,
      event_count,
      engagement_rate,
      top_page_path,
      top_page_views
    FROM {table_fqn("tenant_engagement_daily")}
    WHERE {_tenant_filter(scope)}
      AND date BETWEEN DATE({_sql_quote(start_date)}) AND DATE({_sql_quote(end_date)})
    ORDER BY date, tenant_id
    """
    return run_bq_query(sql)


def load_revenue_daily(scope: str, start_date: str, end_date: str) -> pd.DataFrame:
    sql = f"""
    SELECT
      date,
      tenant_id,
      total_revenue,
      total_orders,
      items_sold,
      unique_buyers,
      paid_orders
    FROM {table_fqn("tenant_sales_daily")}
    WHERE {_tenant_filter(scope)}
      AND date BETWEEN DATE({_sql_quote(start_date)}) AND DATE({_sql_quote(end_date)})
    ORDER BY date, tenant_id
    """
    return run_bq_query(sql)


def load_top_items(scope: str, month_yyyy_mm: str) -> pd.DataFrame:
    sql = f"""
    SELECT
      tenant_id,
      month,
      product_display,
      items_sold,
      total_revenue,
      total_orders,
      rank_in_month
    FROM {table_fqn("tenant_top_items_monthly")}
    WHERE {_tenant_filter(scope)}
      AND FORMAT_DATE('%Y-%m', month) = {_sql_quote(month_yyyy_mm)}
      AND rank_in_month <= 10
    ORDER BY tenant_id, rank_in_month
    """
    return run_bq_query(sql)


def load_top_items_in_range(scope: str, start_date: str, end_date: str) -> pd.DataFrame:
    sql = f"""
    SELECT
      product_display,
      SUM(CASE WHEN NOT is_cancelled THEN quantity ELSE 0 END) AS items_sold,
      SUM(CASE WHEN NOT is_cancelled THEN line_net_revenue ELSE 0 END) AS total_revenue,
      COUNT(DISTINCT CASE WHEN NOT is_cancelled THEN order_id END) AS total_orders
    FROM {table_fqn("tenant_sales_order_items")}
    WHERE {_tenant_filter(scope)}
      AND order_date BETWEEN DATE({_sql_quote(start_date)}) AND DATE({_sql_quote(end_date)})
    GROUP BY product_display
    HAVING items_sold > 0 OR total_revenue > 0 OR total_orders > 0
    ORDER BY items_sold DESC, total_revenue DESC, product_display
    LIMIT 10
    """
    return run_bq_query(sql)


def get_date_bounds(scope: str, table_name: str, date_col: str = "date") -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    sql = f"""
    SELECT
      MIN({date_col}) AS min_date,
      MAX({date_col}) AS max_date
    FROM {table_fqn(table_name)}
    WHERE {_tenant_filter(scope)}
    """
    df = run_bq_query(sql)
    if df.empty:
        return None, None
    return pd.to_datetime(df.iloc[0]["min_date"]), pd.to_datetime(df.iloc[0]["max_date"])


def load_admin_comparison(scope: str = "admin") -> pd.DataFrame:
    sql = f"""
    WITH aud AS (
      SELECT
        tenant_id,
        SUM(new_users) AS new_users_this_month,
        MAX(active_users) AS mau
      FROM {table_fqn("tenant_audience_daily")}
      WHERE {_tenant_filter(scope)}
        AND month = (
          SELECT MAX(month)
          FROM {table_fqn("tenant_audience_daily")}
          WHERE {_tenant_filter(scope)}
        )
      GROUP BY tenant_id
    ),
    rev AS (
      SELECT
        tenant_id,
        SUM(total_revenue) AS revenue_this_month,
        SUM(total_orders) AS total_orders_this_month,
        SUM(items_sold) AS items_sold_this_month
      FROM {table_fqn("tenant_sales_daily")}
      WHERE {_tenant_filter(scope)}
        AND month = (
          SELECT MAX(month)
          FROM {table_fqn("tenant_sales_daily")}
          WHERE {_tenant_filter(scope)}
        )
      GROUP BY tenant_id
    ),
    eng AS (
      SELECT
        tenant_id,
        SUM(screen_page_views) AS total_page_views_this_month
      FROM {table_fqn("tenant_engagement_daily")}
      WHERE {_tenant_filter(scope)}
        AND month = (
          SELECT MAX(month)
          FROM {table_fqn("tenant_engagement_daily")}
          WHERE {_tenant_filter(scope)}
        )
      GROUP BY tenant_id
    )
    SELECT
      COALESCE(aud.tenant_id, rev.tenant_id, eng.tenant_id) AS tenant_id,
      COALESCE(aud.new_users_this_month, 0) AS new_users_this_month,
      COALESCE(aud.mau, 0) AS mau,
      COALESCE(rev.revenue_this_month, 0) AS revenue_this_month,
      COALESCE(rev.total_orders_this_month, 0) AS total_orders_this_month,
      COALESCE(rev.items_sold_this_month, 0) AS items_sold_this_month,
      COALESCE(eng.total_page_views_this_month, 0) AS total_page_views_this_month
    FROM aud
    FULL OUTER JOIN rev
      ON aud.tenant_id = rev.tenant_id
    FULL OUTER JOIN eng
      ON COALESCE(aud.tenant_id, rev.tenant_id) = eng.tenant_id
    ORDER BY tenant_id
    """
    return run_bq_query(sql)