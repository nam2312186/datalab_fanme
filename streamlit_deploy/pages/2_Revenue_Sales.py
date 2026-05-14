"""Doanh thu & Bán hàng"""
from __future__ import annotations

import html
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from streamlit_deploy.bootstrap import bootstrap_pythonpath

bootstrap_pythonpath()

from streamlit_deploy.services.auth import resolve_scope
from streamlit_deploy.services.common import (
    apply_auto_refresh,
    display_text,
    growth_text,
    resolve_admin_view,
    scope_label,
)
from streamlit_deploy.services.dashboard_service import (
    get_date_bounds,
    get_revenue_overview,
    load_revenue_daily,
    load_top_items_in_range,
)


def inject_metric_card_css() -> None:
    st.markdown(
        """
        <style>
        .metric-card-custom {
            border: 1px solid rgba(128,128,128,0.25);
            border-radius: 0.75rem;
            padding: 0.9rem 1rem;
            min-height: 112px;
            background: rgba(255,255,255,0.02);
        }
        .metric-card-label {
            font-size: 0.9rem;
            color: rgba(128,128,128,0.95);
            margin-bottom: 0.45rem;
        }
        .metric-card-value {
            font-size: 0.95rem;
            font-weight: 600;
            line-height: 1.4;
            white-space: normal;
            word-break: break-word;
            overflow-wrap: anywhere;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_wrapped_metric_card(label: str, value: str) -> None:
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    st.markdown(
        f"""
        <div class="metric-card-custom">
            <div class="metric-card-label">{safe_label}</div>
            <div class="metric-card-value">{safe_value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Doanh thu & Bán hàng", page_icon="💰", layout="wide")
apply_auto_refresh("deploy_revenue_autorefresh")
inject_metric_card_css()

base_scope = resolve_scope()
selected_view, effective_scope = resolve_admin_view(base_scope, key="revenue_admin_view")

st.title("Doanh thu & Bán hàng (Tiền tệ)")
st.caption(
    f"Scope gốc: {scope_label(base_scope)} | "
    f"Đang xem: {scope_label(selected_view)} | "
    f"Nguồn: BigQuery"
)

overview = get_revenue_overview(effective_scope)
min_date, max_date = get_date_bounds(effective_scope, "tenant_sales_daily")

if min_date is None or max_date is None:
    st.info("Chưa có dữ liệu bán hàng.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Tổng doanh thu", f"{overview.values['total_revenue_all_time']:,.0f}")
c2.metric(
    "Doanh thu tháng này",
    f"{overview.values['revenue_this_month']:,.0f}",
    growth_text(overview.values["revenue_growth_pct"]),
)
c3.metric("Tổng đơn hàng tháng này", f"{overview.values['total_orders_this_month']:,.0f}")

with c4:
    render_wrapped_metric_card(
        "Sản phẩm bán chạy nhất",
        display_text(overview.values["top_selling_item"], "Chưa có dữ liệu"),
    )

if overview.current_month:
    st.caption(f"Tháng doanh thu được sử dụng: {overview.current_month}")

st.subheader("Khoảng thời gian")
default_start = max(min_date, max_date - pd.Timedelta(days=29))
date_range = st.date_input(
    "Chọn khoảng thời gian",
    value=(default_start.date(), max_date.date()),
    min_value=min_date.date(),
    max_value=max_date.date(),
)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = default_start.date(), max_date.date()

daily_df = load_revenue_daily(effective_scope, start_date.isoformat(), end_date.isoformat())
top_df = load_top_items_in_range(effective_scope, start_date.isoformat(), end_date.isoformat())
selected_range_orders = float(daily_df["total_orders"].sum()) if not daily_df.empty else 0.0
selected_range_revenue = float(daily_df["total_revenue"].sum()) if not daily_df.empty else 0.0

st.metric("Tổng đơn hàng trong khoảng đã chọn", f"{selected_range_orders:,.0f}")
st.metric("Tổng doanh thu trong khoảng đã chọn", f"{selected_range_revenue:,.0f}")

if not daily_df.empty:
    revenue_plot = daily_df.pivot_table(index="date", columns="tenant_id", values="total_revenue", aggfunc="sum").fillna(0)
    orders_plot = daily_df.pivot_table(index="date", columns="tenant_id", values="total_orders", aggfunc="sum").fillna(0)

    left_chart, right_chart = st.columns(2)

    with left_chart:
        st.subheader("Doanh thu theo ngày")
        st.line_chart(revenue_plot)

    with right_chart:
        st.subheader("Đơn hàng theo ngày")
        st.line_chart(orders_plot)

left, right = st.columns(2)

with left:
    st.subheader("Sản phẩm bán chạy nhất theo khoảng đã chọn")
    if top_df.empty:
        st.info("Không có dữ liệu sản phẩm bán chạy trong khoảng đã chọn.")
    else:
        chart_df = top_df[["product_display", "items_sold"]].copy().set_index("product_display")
        st.bar_chart(chart_df)
        st.dataframe(top_df, width="stretch")

with right:
    st.subheader("Dữ liệu doanh thu")
    if daily_df.empty:
        st.info("Không có dữ liệu.")
    else:
        st.dataframe(daily_df, width="stretch")