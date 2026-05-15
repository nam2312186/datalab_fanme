"""Tương tác"""
from __future__ import annotations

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
    inject_responsive_metric_css,
    render_responsive_metric_grid,
    resolve_admin_view,
    scope_label,
)
from streamlit_deploy.services.dashboard_service import (
    get_date_bounds,
    get_engagement_overview,
    load_engagement_daily,
)


apply_auto_refresh("deploy_engagement_autorefresh")

base_scope = resolve_scope()
selected_view, effective_scope = resolve_admin_view(base_scope, key="engagement_admin_view")

st.title("Tương tác")
st.caption(
    f"Scope gốc: {scope_label(base_scope)} | "
    f"Đang xem: {scope_label(selected_view)} | "
    f"Nguồn: BigQuery"
)

overview = get_engagement_overview(effective_scope)
min_date, max_date = get_date_bounds(effective_scope, "tenant_engagement_daily")

if min_date is None or max_date is None:
    st.info("Chưa có dữ liệu tương tác.")
    st.stop()

inject_responsive_metric_css()
render_responsive_metric_grid(
    [
        {
            "label": "Tổng lượt xem trang tháng này",
            "value": f"{overview.values['total_page_views_this_month']:,.0f}",
            "tone": "engagement",
        },
    ]
)

if overview.current_month:
    st.caption(f"Tháng tương tác được sử dụng: {overview.current_month}")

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

df = load_engagement_daily(
    effective_scope,
    start_date.isoformat(),
    end_date.isoformat(),
)

selected_range_page_views = float(df["screen_page_views"].sum()) if not df.empty else 0.0

render_responsive_metric_grid(
    [
        {
            "label": "Tổng lượt xem trang trong khoảng đã chọn",
            "value": f"{selected_range_page_views:,.0f}",
            "tone": "engagement",
        }
    ]
)

if df.empty:
    st.info("Không có dữ liệu trong khoảng thời gian đã chọn.")
    st.stop()

page_view_plot = df.pivot_table(
    index="date",
    columns="tenant_id",
    values="screen_page_views",
    aggfunc="sum",
).fillna(0)

engaged_plot = df.pivot_table(
    index="date",
    columns="tenant_id",
    values="engaged_sessions",
    aggfunc="sum",
).fillna(0)

left, right = st.columns(2)

with left:
    st.subheader("Lượt xem trang theo ngày")
    st.line_chart(page_view_plot)

with right:
    st.subheader("Phiên tương tác theo ngày")
    st.line_chart(engaged_plot)

st.subheader("Dữ liệu tương tác")
st.dataframe(df, width="stretch")