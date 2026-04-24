from __future__ import annotations

import math
from datetime import date

import pandas as pd


OUTPUT_TABLE = "tenant_snapshot"
OUTPUT_FILENAME = "tenant_snapshot.parquet"


def _current_month_floor(today: date) -> date:
    return today.replace(day=1)


def _previous_month_floor(month_start: date) -> date:
    if month_start.month == 1:
        return month_start.replace(year=month_start.year - 1, month=12)
    return month_start.replace(month=month_start.month - 1)


def _growth(current: float, previous: float) -> float | None:
    if previous in (0, 0.0, None) or (isinstance(previous, float) and math.isnan(previous)):
        return None
    return ((current - previous) / previous) * 100.0


def build_tenant_snapshot(
    audience_daily: pd.DataFrame,
    revenue_daily: pd.DataFrame,
    engagement_daily: pd.DataFrame,
    top_items_monthly: pd.DataFrame,
) -> pd.DataFrame:
    today = date.today()
    month_start = _current_month_floor(today)
    prev_month_start = _previous_month_floor(month_start)

    tenants = sorted(
        set(audience_daily.get("tenant_id", []))
        | set(revenue_daily.get("tenant_id", []))
        | set(engagement_daily.get("tenant_id", []))
        | set(top_items_monthly.get("tenant_id", []))
    )

    rows: list[dict] = []

    for tenant_id in tenants:
        aud = audience_daily[audience_daily["tenant_id"] == tenant_id].copy()
        rev = revenue_daily[revenue_daily["tenant_id"] == tenant_id].copy()
        eng = engagement_daily[engagement_daily["tenant_id"] == tenant_id].copy()
        top = top_items_monthly[top_items_monthly["tenant_id"] == tenant_id].copy()

        if not aud.empty:
            aud["month"] = pd.to_datetime(aud["month"]).dt.date
        if not rev.empty:
            rev["month"] = pd.to_datetime(rev["month"]).dt.date
        if not eng.empty:
            eng["month"] = pd.to_datetime(eng["month"]).dt.date
        if not top.empty:
            top["month"] = pd.to_datetime(top["month"]).dt.date

        aud_curr = aud[aud["month"] == month_start]
        aud_prev = aud[aud["month"] == prev_month_start]

        rev_curr = rev[rev["month"] == month_start]
        rev_prev = rev[rev["month"] == prev_month_start]

        eng_curr = eng[eng["month"] == month_start]

        top_curr = top[(top["month"] == month_start) & (top["rank_in_month"] == 1)]

        new_users_this_month = float(aud_curr.get("new_users", pd.Series(dtype=float)).sum()) if not aud_curr.empty else 0.0
        new_users_prev_month = float(aud_prev.get("new_users", pd.Series(dtype=float)).sum()) if not aud_prev.empty else 0.0
        total_users_all_time = float(aud.get("new_users", pd.Series(dtype=float)).sum()) if not aud.empty else 0.0
        mau_current_month_proxy = float(aud_curr.get("active_users", pd.Series(dtype=float)).max()) if not aud_curr.empty else 0.0

        revenue_this_month = float(rev_curr.get("total_revenue", pd.Series(dtype=float)).sum()) if not rev_curr.empty else 0.0
        revenue_prev_month = float(rev_prev.get("total_revenue", pd.Series(dtype=float)).sum()) if not rev_prev.empty else 0.0
        total_revenue_all_time = float(rev.get("total_revenue", pd.Series(dtype=float)).sum()) if not rev.empty else 0.0
        total_orders_this_month = float(rev_curr.get("purchase_event_count", pd.Series(dtype=float)).sum()) if not rev_curr.empty else 0.0

        total_page_views_this_month = float(eng_curr.get("screen_page_views", pd.Series(dtype=float)).sum()) if not eng_curr.empty else 0.0

        top_item_name = None
        top_item_qty = None
        if not top_curr.empty:
            first = top_curr.iloc[0]
            top_item_name = first.get("item_name")
            top_item_qty = float(first.get("items_purchased", 0) or 0)

        rows.append(
            {
                "tenant_id": tenant_id,
                "snapshot_date": today,
                "current_month": month_start,
                "previous_month": prev_month_start,
                "total_users_all_time_proxy": total_users_all_time,
                "new_users_this_month": new_users_this_month,
                "new_users_prev_month": new_users_prev_month,
                "new_users_growth_pct": _growth(new_users_this_month, new_users_prev_month),
                "mau_current_month_proxy": mau_current_month_proxy,
                "total_revenue_all_time": total_revenue_all_time,
                "revenue_this_month": revenue_this_month,
                "revenue_prev_month": revenue_prev_month,
                "revenue_growth_pct": _growth(revenue_this_month, revenue_prev_month),
                "total_orders_this_month": total_orders_this_month,
                "top_selling_item": top_item_name,
                "top_selling_item_qty": top_item_qty,
                "total_page_views_this_month": total_page_views_this_month,
            }
        )

    return pd.DataFrame(rows)
