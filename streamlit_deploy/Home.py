from __future__ import annotations

import html
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from streamlit_deploy.bootstrap import bootstrap_pythonpath

bootstrap_pythonpath()

from streamlit_deploy.services.auth import resolve_scope
from streamlit_deploy.services.common import (
    apply_auto_refresh,
    display_int,
    display_text,
    growth_text,
    resolve_admin_view,
    scope_label,
)
from streamlit_deploy.services.dashboard_service import (
    get_audience_overview,
    get_engagement_overview,
    get_revenue_overview,
    load_admin_comparison,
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


st.set_page_config(page_title="Admin Tenant Data Dashboard", page_icon="📊", layout="wide")
apply_auto_refresh("deploy_home_autorefresh")
inject_metric_card_css()

base_scope = resolve_scope()
selected_view, effective_scope = resolve_admin_view(base_scope, key="home_admin_view")

st.title("Admin Tenant Data Dashboard")
st.caption(
    f"Scope gốc: {scope_label(base_scope)} | "
    f"Đang xem: {scope_label(selected_view)} | "
    f"Source: BigQuery reporting dataset"
)

aud = get_audience_overview(effective_scope)
rev = get_revenue_overview(effective_scope)
eng = get_engagement_overview(effective_scope)

st.subheader("1. Audience & Community")
c1, c2, c3 = st.columns(3)
c1.metric("Total users", f"{aud.values['total_users']:,.0f}")
c2.metric(
    "New users this month",
    f"{aud.values['new_users_this_month']:,.0f}",
    growth_text(aud.values["new_users_growth_pct"]),
)
c3.metric("Monthly Active Users (MAU)", f"{aud.values['mau']:,.0f}")
if aud.current_month:
    st.caption(f"Audience month used: {aud.current_month}")

st.divider()

st.subheader("2. Revenue & Sales (Monetization)")
c4, c5, c6, c7 = st.columns(4)
c4.metric("Total Revenue", f"{rev.values['total_revenue_all_time']:,.0f}")
c5.metric(
    "Revenue this month",
    f"{rev.values['revenue_this_month']:,.0f}",
    growth_text(rev.values["revenue_growth_pct"]),
)
c6.metric("Total order this month", f"{rev.values['total_orders_this_month']:,.0f}")

with c7:
    render_wrapped_metric_card(
        "Top-selling item",
        display_text(rev.values["top_selling_item"], "Chưa có dữ liệu"),
    )

st.caption(f"Top item qty: {display_int(rev.values['top_selling_item_qty'])}")
if rev.current_month:
    st.caption(f"Revenue month used: {rev.current_month}")

st.divider()

st.subheader("3. Engagement")
c8 = st.columns(1)[0]
c8.metric("Total page views this month", f"{eng.values['total_page_views_this_month']:,.0f}")
if eng.current_month:
    st.caption(f"Engagement month used: {eng.current_month}")

if base_scope == "admin" and selected_view == "all":
    st.divider()
    st.subheader("So sánh nghệ sĩ hiện tại")

    comparison_df = load_admin_comparison("admin")

    if comparison_df.empty:
        st.info("Chưa có dữ liệu so sánh nghệ sĩ.")
    else:
        left, right = st.columns(2)

        with left:
            st.markdown("**Revenue this month theo nghệ sĩ**")
            chart_df = comparison_df[["tenant_id", "revenue_this_month"]].copy().set_index("tenant_id")
            st.bar_chart(chart_df)

            st.markdown("**Orders this month theo nghệ sĩ**")
            chart_df = comparison_df[["tenant_id", "total_orders_this_month"]].copy().set_index("tenant_id")
            st.bar_chart(chart_df)

        with right:
            st.markdown("**Page views this month theo nghệ sĩ**")
            chart_df = comparison_df[["tenant_id", "total_page_views_this_month"]].copy().set_index("tenant_id")
            st.bar_chart(chart_df)

            st.markdown("**MAU theo nghệ sĩ**")
            chart_df = comparison_df[["tenant_id", "mau"]].copy().set_index("tenant_id")
            st.bar_chart(chart_df)

        st.subheader("Bảng so sánh tổng hợp")
        st.dataframe(comparison_df, width="stretch")