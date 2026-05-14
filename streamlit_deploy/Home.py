from __future__ import annotations

import html
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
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
    get_date_bounds,
    get_engagement_overview,
    get_revenue_overview,
    load_audience_daily,
    load_admin_comparison,
    load_engagement_daily,
    load_revenue_daily,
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


def render_home_page() -> None:
    apply_auto_refresh("deploy_home_autorefresh")
    inject_metric_card_css()

    base_scope = resolve_scope()
    selected_view, effective_scope = resolve_admin_view(base_scope, key="home_admin_view")

    st.title("Bảng dữ liệu quản trị")
    st.caption(
        f"Scope gốc: {scope_label(base_scope)} | "
        f"Đang xem: {scope_label(selected_view)} | "
        f"Nguồn: Bộ dữ liệu báo cáo BigQuery"
    )

    aud = get_audience_overview(effective_scope)
    rev = get_revenue_overview(effective_scope)
    eng = get_engagement_overview(effective_scope)

    st.subheader("1. Khán giả & Cộng đồng")
    c1, c2, c3 = st.columns(3)

    c1.metric("Tổng người dùng", f"{aud.values['total_users']:,.0f}")
    c2.metric(
        "Người dùng mới tháng này",
        f"{aud.values['new_users_this_month']:,.0f}",
        growth_text(aud.values["new_users_growth_pct"]),
    )
    c3.metric(
        "Người dùng hoạt động hàng tháng (Monthly Active Users - MAU)",
        f"{aud.values['mau']:,.0f}",
    )

    if aud.current_month:
        st.caption(f"Tháng Khán giả được sử dụng: {aud.current_month}")

    st.divider()

    st.subheader("2. Doanh thu & Bán hàng (Tiền tệ)")
    c4, c5, c6, c7 = st.columns(4)

    c4.metric("Tổng doanh thu", f"{rev.values['total_revenue_all_time']:,.0f}")
    c5.metric(
        "Doanh thu tháng này",
        f"{rev.values['revenue_this_month']:,.0f}",
        growth_text(rev.values["revenue_growth_pct"]),
    )
    c6.metric("Tổng đơn hàng tháng này", f"{rev.values['total_orders_this_month']:,.0f}")

    with c7:
        render_wrapped_metric_card(
            "Sản phẩm bán chạy nhất",
            display_text(rev.values["top_selling_item"], "Chưa có dữ liệu"),
        )

    st.caption(f"Số lượng sản phẩm bán chạy: {display_int(rev.values['top_selling_item_qty'])}")

    if rev.current_month:
        st.caption(f"Tháng doanh thu được sử dụng: {rev.current_month}")

    st.divider()

    st.subheader("3. Tương tác")
    c8 = st.columns(1)[0]
    c8.metric(
        "Tổng lượt xem trang tháng này",
        f"{eng.values['total_page_views_this_month']:,.0f}",
    )

    if eng.current_month:
        st.caption(f"Tháng tương tác được sử dụng: {eng.current_month}")

    aud_min, aud_max = get_date_bounds(effective_scope, "tenant_audience_daily")
    rev_min, rev_max = get_date_bounds(effective_scope, "tenant_sales_daily")
    eng_min, eng_max = get_date_bounds(effective_scope, "tenant_engagement_daily")

    if None not in (aud_min, aud_max, rev_min, rev_max, eng_min, eng_max):
        common_min = max(aud_min, rev_min, eng_min)
        common_max = min(aud_max, rev_max, eng_max)

        if common_min <= common_max:
            st.divider()
            st.subheader("Khoảng thời gian")

            default_start = max(common_min, common_max - pd.Timedelta(days=29))

            date_range = st.date_input(
                "Chọn khoảng thời gian",
                value=(default_start.date(), common_max.date()),
                min_value=common_min.date(),
                max_value=common_max.date(),
            )

            if isinstance(date_range, tuple) and len(date_range) == 2:
                start_date, end_date = date_range
            else:
                start_date, end_date = default_start.date(), common_max.date()

            aud_df = load_audience_daily(
                effective_scope,
                start_date.isoformat(),
                end_date.isoformat(),
            )
            rev_df = load_revenue_daily(
                effective_scope,
                start_date.isoformat(),
                end_date.isoformat(),
            )
            eng_df = load_engagement_daily(
                effective_scope,
                start_date.isoformat(),
                end_date.isoformat(),
            )

            r1, r2, r3 = st.columns(3)

            r1.metric(
                "Tổng người dùng trong khoảng đã chọn",
                f"{float(aud_df['total_users'].sum()) if not aud_df.empty else 0.0:,.0f}",
            )
            r2.metric(
                "Tổng doanh thu trong khoảng đã chọn",
                f"{float(rev_df['total_revenue'].sum()) if not rev_df.empty else 0.0:,.0f}",
            )
            r3.metric(
                "Tổng lượt xem trang trong khoảng đã chọn",
                f"{float(eng_df['screen_page_views'].sum()) if not eng_df.empty else 0.0:,.0f}",
            )

            st.caption("Các số liệu này được tính theo cùng một khoảng thời gian đã chọn ở Home.")

    if base_scope == "admin" and selected_view == "all":
        st.divider()
        st.subheader("So sánh nghệ sĩ hiện tại")

        comparison_df = load_admin_comparison("admin")

        if comparison_df.empty:
            st.info("Chưa có dữ liệu so sánh nghệ sĩ.")
        else:
            left, right = st.columns(2)

            with left:
                st.markdown("**Doanh thu tháng này theo nghệ sĩ**")
                chart_df = comparison_df[["tenant_id", "revenue_this_month"]].copy().set_index("tenant_id")
                st.bar_chart(chart_df)

                st.markdown("**Đơn hàng tháng này theo nghệ sĩ**")
                chart_df = comparison_df[["tenant_id", "total_orders_this_month"]].copy().set_index("tenant_id")
                st.bar_chart(chart_df)

            with right:
                st.markdown("**Lượt xem trang tháng này theo nghệ sĩ**")
                chart_df = comparison_df[["tenant_id", "total_page_views_this_month"]].copy().set_index("tenant_id")
                st.bar_chart(chart_df)

                st.markdown("**Người dùng hoạt động hàng tháng theo nghệ sĩ (Monthly Active Users - MAU)**")
                chart_df = comparison_df[["tenant_id", "mau"]].copy().set_index("tenant_id")
                st.bar_chart(chart_df)

            st.subheader("Bảng so sánh tổng hợp")
            st.dataframe(comparison_df, width="stretch")


def main() -> None:
    st.set_page_config(
        page_title="Bảng dữ liệu quản trị",
        page_icon="📊",
        layout="wide",
    )

    pages = [
        st.Page(
            render_home_page,
            title="Tổng quan",
            icon="🏠",
            default=True,
        ),
        st.Page(
            "pages/1_Audience_Community.py",
            title="Khán giả & Cộng đồng",
            icon="👥",
        ),
        st.Page(
            "pages/2_Revenue_Sales.py",
            title="Doanh thu & Bán hàng",
            icon="💰",
        ),
        st.Page(
            "pages/3_Engagement.py",
            title="Tương tác",
            icon="📈",
        ),
    ]

    pg = st.navigation(pages)
    pg.run()


if __name__ == "__main__":
    main()