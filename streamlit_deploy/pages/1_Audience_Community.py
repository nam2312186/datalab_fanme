"""Khán giả & Cộng đồng"""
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
    growth_text,
    inject_responsive_metric_css,
    render_responsive_metric_grid,
    resolve_admin_view,
    scope_label,
)
from streamlit_deploy.services.dashboard_service import (
    get_audience_overview,
    get_date_bounds,
    load_audience_daily,
)


apply_auto_refresh("deploy_audience_autorefresh")

base_scope = resolve_scope()
selected_view, effective_scope = resolve_admin_view(base_scope, key="audience_admin_view")

st.title("Khán giả & Cộng đồng")
st.caption(
    f"Scope gốc: {scope_label(base_scope)} | "
    f"Đang xem: {scope_label(selected_view)} | "
    f"Nguồn: BigQuery"
)

overview = get_audience_overview(effective_scope)
min_date, max_date = get_date_bounds(effective_scope, "tenant_audience_daily")

if min_date is None or max_date is None:
    st.info("Chưa có dữ liệu khán giả.")
    st.stop()

inject_responsive_metric_css()
render_responsive_metric_grid(
    [
        {
            "label": "Tổng người dùng",
            "value": f"{overview.values['total_users']:,.0f}",
            "tone": "audience",
        },
        {
            "label": "Người dùng mới tháng này",
            "value": f"{overview.values['new_users_this_month']:,.0f}",
            "trend": growth_text(overview.values["new_users_growth_pct"]),
            "tone": "audience",
        },
        {
            "label": "Người dùng hoạt động hàng tháng (Monthly Active Users - MAU)",
            "value": f"{overview.values['mau']:,.0f}",
            "tone": "audience",
        },
    ]
)

if overview.current_month:
    st.caption(f"Tháng Khán giả được sử dụng: {overview.current_month}")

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

df = load_audience_daily(
    effective_scope,
    start_date.isoformat(),
    end_date.isoformat(),
)

selected_range_total_users = float(df["total_users"].sum()) if not df.empty else 0.0

render_responsive_metric_grid(
    [
        {
            "label": "Tổng người dùng trong khoảng đã chọn",
            "value": f"{selected_range_total_users:,.0f}",
            "tone": "audience",
        }
    ]
)

if df.empty:
    st.info("Không có dữ liệu trong khoảng thời gian đã chọn.")
    st.stop()

pivot_new = df.pivot_table(
    index="date",
    columns="tenant_id",
    values="new_users",
    aggfunc="sum",
).fillna(0)

pivot_active = df.pivot_table(
    index="date",
    columns="tenant_id",
    values="active_users",
    aggfunc="sum",
).fillna(0)

left, right = st.columns(2)

with left:
    st.subheader("Người dùng mới theo ngày")
    st.line_chart(pivot_new)

with right:
    st.subheader("Người dùng hoạt động theo ngày")
    st.line_chart(pivot_active)

st.subheader("Dữ liệu Khán giả")
st.dataframe(df, width="stretch")