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
from streamlit_deploy.services.common import apply_auto_refresh, growth_text, resolve_admin_view, scope_label
from streamlit_deploy.services.dashboard_service import (
    get_audience_overview,
    get_date_bounds,
    load_audience_daily,
)

st.set_page_config(page_title="Audience & Community", page_icon="👥", layout="wide")
apply_auto_refresh("deploy_audience_autorefresh")

base_scope = resolve_scope()
selected_view, effective_scope = resolve_admin_view(base_scope, key="audience_admin_view")

st.title("Audience & Community")
st.caption(
    f"Scope gốc: {scope_label(base_scope)} | "
    f"Đang xem: {scope_label(selected_view)} | "
    f"Source: BigQuery"
)

overview = get_audience_overview(effective_scope)
min_date, max_date = get_date_bounds(effective_scope, "tenant_audience_daily")

if min_date is None or max_date is None:
    st.info("Chưa có dữ liệu audience.")
    st.stop()

default_start = max(min_date, max_date - pd.Timedelta(days=29))
date_range = st.date_input(
    "Khoảng thời gian",
    value=(default_start.date(), max_date.date()),
    min_value=min_date.date(),
    max_value=max_date.date(),
)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = default_start.date(), max_date.date()

df = load_audience_daily(effective_scope, start_date.isoformat(), end_date.isoformat())

c1, c2, c3 = st.columns(3)
c1.metric("Total users", f"{overview.values['total_users']:,.0f}")
c2.metric(
    "New users this month",
    f"{overview.values['new_users_this_month']:,.0f}",
    growth_text(overview.values["new_users_growth_pct"]),
)
c3.metric("Monthly Active Users (MAU)", f"{overview.values['mau']:,.0f}")

if overview.current_month:
    st.caption(f"Audience month used: {overview.current_month}")

if df.empty:
    st.info("Không có dữ liệu trong khoảng thời gian đã chọn.")
    st.stop()

pivot_new = df.pivot_table(index="date", columns="tenant_id", values="new_users", aggfunc="sum").fillna(0)
pivot_active = df.pivot_table(index="date", columns="tenant_id", values="active_users", aggfunc="sum").fillna(0)

left, right = st.columns(2)

with left:
    st.subheader("New users theo ngày")
    st.line_chart(pivot_new)

with right:
    st.subheader("Active users theo ngày")
    st.line_chart(pivot_active)

st.subheader("Audience data")
st.dataframe(df, width="stretch")