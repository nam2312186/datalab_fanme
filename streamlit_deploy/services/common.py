from __future__ import annotations

import html
import os
from typing import Any

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh


def active_artists() -> list[str]:
    raw = os.getenv("ACTIVE_ARTISTS", "jukysan,anhsangaza")
    return [x.strip() for x in raw.split(",") if x.strip()]


def scope_tenants(scope: str) -> list[str]:
    if scope == "admin":
        return active_artists()
    return [scope]


def scope_label(scope: str) -> str:
    mapping = {
        "admin": "Admin",
        "all": "Tất cả nghệ sĩ",
        "jukysan": "Juky San",
        "anhsangaza": "Ánh Sáng Aza",
    }
    return mapping.get(scope, scope)


def apply_auto_refresh(key: str) -> None:
    ms = int(os.getenv("STREAMLIT_AUTO_REFRESH_MS", "3600000"))
    st_autorefresh(interval=ms, key=key)


def inject_responsive_metric_css() -> None:
    st.markdown(
        """
        <style>
        .responsive-metric-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 0.9rem;
            align-items: stretch;
            width: 100%;
            margin-top: 0.7rem;
            margin-bottom: 0.8rem;
        }

        .responsive-metric-card {
            border: 1px solid rgba(128, 128, 128, 0.28);
            border-radius: 0.85rem;
            background: var(--secondary-background-color);
            padding: 1rem 1rem 0.95rem;
            min-height: 118px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-sizing: border-box;
            position: relative;
            overflow: hidden;
        }

        .responsive-metric-card::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            height: 4px;
            width: 100%;
            background: var(--metric-accent, rgba(128, 128, 128, 0.7));
        }

        .responsive-metric-card.tone-audience {
            --metric-accent: #3b82f6;
        }

        .responsive-metric-card.tone-revenue {
            --metric-accent: #f59e0b;
        }

        .responsive-metric-card.tone-engagement {
            --metric-accent: #10b981;
        }

        .responsive-metric-card.tone-neutral {
            --metric-accent: rgba(128, 128, 128, 0.7);
        }

        .responsive-metric-label {
            font-size: 0.92rem;
            line-height: 1.35;
            color: rgba(128, 128, 128, 0.95);
            font-weight: 650;
            white-space: normal;
            overflow-wrap: anywhere;
            word-break: break-word;
            margin-bottom: 0.55rem;
        }

        .responsive-metric-value {
            font-size: clamp(1.45rem, 2.5vw, 2.25rem);
            line-height: 1.12;
            font-weight: 800;
            color: var(--text-color);
            white-space: normal;
            overflow-wrap: anywhere;
            word-break: break-word;
        }

        .responsive-metric-value-wrapper {
            display: flex;
            align-items: baseline;
            gap: 0.6rem;
        }

        .responsive-metric-trend {
            font-size: 0.95rem;
            line-height: 1.0;
            margin: 0;
            font-weight: 700;
        }

        .responsive-metric-trend.trend-up {
            color: #10b981; /* green */
        }

        .responsive-metric-trend.trend-down {
            color: #ef4444; /* red */
        }

        .responsive-metric-trend.trend-neutral {
            color: rgba(128, 128, 128, 0.95);
        }

        @media (max-width: 640px) {
            .responsive-metric-grid {
                grid-template-columns: 1fr;
            }

            .responsive-metric-card {
                min-height: 108px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_responsive_metric_grid(items: list[dict[str, Any]]) -> None:
    if not items:
        return

    cards: list[str] = []

    for item in items:
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "")))
        trend = item.get("trend")
        tone = html.escape(str(item.get("tone", "neutral")).strip() or "neutral")

        # Determine trend text and CSS class
        trend_text = ""
        trend_class = "trend-neutral"

        if trend not in (None, ""):
            # If numeric, format using growth_text, else accept provided string
            try:
                num = float(trend)
                trend_text = growth_text(num)
                trend_class = "trend-up" if num > 0 else ("trend-down" if num < 0 else "trend-neutral")
            except Exception:
                # treat as string, inspect leading arrow or +/-
                s = str(trend).strip()
                trend_text = s
                if s.startswith("↑") or s.startswith("+"):
                    trend_class = "trend-up"
                elif s.startswith("↓") or s.startswith("-"):
                    trend_class = "trend-down"
                else:
                    trend_class = "trend-neutral"

            trend_html = (
                f'<div class="responsive-metric-trend {trend_class}">' f'{html.escape(trend_text)}' f'</div>'
            )
        else:
            trend_html = ""

        cards.append(
            f'<div class="responsive-metric-card tone-{tone}">'
            f'<div class="responsive-metric-label">{label}</div>'
            f'<div class="responsive-metric-value-wrapper">'
            f'<div class="responsive-metric-value">{value}</div>'
            f'{trend_html}'
            f'</div>'
            f'</div>'
        )

    html_content = (
        '<div class="responsive-metric-grid">'
        f'{"".join(cards)}'
        '</div>'
    )

    st.markdown(html_content, unsafe_allow_html=True)


def growth_text(value: Any) -> str:
    if value is None:
        return "N/A"

    try:
        if pd.isna(value):
            return "N/A"
    except Exception:
        pass

    try:
        num = float(value)
    except Exception:
        return "N/A"

    arrow = "↑" if num > 0 else ("↓" if num < 0 else "→")
    return f"{arrow} {abs(num):.1f}%"


def display_text(value: Any, default: str = "N/A") -> str:
    if value is None:
        return default

    try:
        if pd.isna(value):
            return default
    except Exception:
        pass

    text = str(value).strip()
    return text if text else default


def display_int(value: Any, default: str = "N/A") -> str:
    if value is None:
        return default

    try:
        if pd.isna(value):
            return default
    except Exception:
        pass

    try:
        return f"{int(float(value)):,.0f}"
    except Exception:
        return default


def resolve_admin_view(base_scope: str, key: str = "admin_view") -> tuple[str, str]:
    if base_scope != "admin":
        return base_scope, base_scope

    options = ["all", *active_artists()]

    selected = st.radio(
        "Chế độ xem",
        options=options,
        horizontal=True,
        key=key,
        format_func=scope_label,
    )

    effective_scope = "admin" if selected == "all" else selected
    return selected, effective_scope


def inject_horizontal_navbar_css() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {
            display: none !important;
        }

        [data-testid="collapsedControl"] {
            display: none !important;
        }

        .block-container {
            padding-top: 1rem;
        }

        .fanme-navbar-title {
            margin: 0.15rem 0 0.8rem 0;
            font-size: 1.12rem;
            font-weight: 800;
            color: var(--text-color, #111827);
        }

        div[data-testid="stPageLink"] {
            width: 100%;
        }

        div[data-testid="stPageLink"] a,
        a[data-testid="stPageLink"] {
            min-height: 58px !important;
            height: auto !important;
            padding: 0.65rem 0.75rem !important;
            border-radius: 0.65rem !important;
            border: 1px solid rgba(128, 128, 128, 0.35) !important;
            background: var(--secondary-background-color, #f8fafc) !important;
            color: var(--text-color, #111827) !important;
            box-shadow: none !important;
            text-decoration: none !important;
            transition: all 0.15s ease-in-out !important;
            justify-content: center !important;
            align-items: center !important;
            text-align: center !important;
            box-sizing: border-box !important;
            overflow: visible !important;
        }

        div[data-testid="stPageLink"] a p,
        a[data-testid="stPageLink"] p,
        div[data-testid="stPageLink"] a span,
        a[data-testid="stPageLink"] span,
        div[data-testid="stPageLink"] a div,
        a[data-testid="stPageLink"] div {
            color: var(--text-color, #111827) !important;
            opacity: 1 !important;
            visibility: visible !important;
            font-size: 0.95rem !important;
            font-weight: 700 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
            text-align: center !important;
            line-height: 1.25 !important;
            margin: 0 !important;
            overflow: visible !important;
            text-overflow: unset !important;
        }

        div[data-testid="stPageLink"] a:hover,
        a[data-testid="stPageLink"]:hover {
            border-color: #2563eb !important;
            background: rgba(37, 99, 235, 0.12) !important;
            color: var(--text-color, #111827) !important;
            transform: translateY(-1px);
        }

        div[data-testid="stPageLink"] a:hover p,
        a[data-testid="stPageLink"]:hover p,
        div[data-testid="stPageLink"] a:hover span,
        a[data-testid="stPageLink"]:hover span,
        div[data-testid="stPageLink"] a:hover div,
        a[data-testid="stPageLink"]:hover div,
        div[data-testid="stPageLink"] a:hover *,
        a[data-testid="stPageLink"]:hover * {
            color: var(--text-color, #111827) !important;
            opacity: 1 !important;
            visibility: visible !important;
        }

        .fanme-nav-active {
            min-height: 58px;
            height: auto;
            padding: 0.65rem 0.75rem;
            border-radius: 0.65rem;
            border: 2px solid #2563eb;
            background: #2563eb !important;
            color: #ffffff !important;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.45rem;
            font-size: 0.95rem;
            font-weight: 900;
            box-shadow:
                0 0 0 3px rgba(37, 99, 235, 0.18),
                0 8px 18px rgba(37, 99, 235, 0.22);
            transform: translateY(-1px);
            width: 100%;
            box-sizing: border-box;
            text-align: center;
            line-height: 1.25;
            overflow: visible;
        }

        .fanme-nav-active-icon {
            flex: 0 0 auto;
            color: #ffffff !important;
            font-weight: 900 !important;
        }

        .fanme-nav-active-label {
            color: #ffffff !important;
            font-weight: 900 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
            line-height: 1.25 !important;
            text-align: center !important;
        }

        @media (max-width: 768px) {
            div[data-testid="stPageLink"] a,
            a[data-testid="stPageLink"],
            .fanme-nav-active {
                min-height: 56px !important;
                padding: 0.55rem 0.5rem !important;
            }

            div[data-testid="stPageLink"] a p,
            a[data-testid="stPageLink"] p,
            div[data-testid="stPageLink"] a span,
            a[data-testid="stPageLink"] span,
            .fanme-nav-active,
            .fanme-nav-active-label {
                font-size: 0.85rem !important;
                white-space: normal !important;
                text-align: center !important;
                line-height: 1.25 !important;
                overflow-wrap: anywhere !important;
                word-break: break-word !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_horizontal_navbar(
    nav_items: list[tuple[Any, str, str]],
    current_page_title: str = "",
) -> None:
    st.markdown(
        '<div class="fanme-navbar-title">FanMe Data Dashboard</div>',
        unsafe_allow_html=True,
    )

    cols = st.columns(len(nav_items), gap="small")

    for col, (page, label, icon) in zip(cols, nav_items):
        with col:
            if label == current_page_title:
                safe_icon = html.escape(icon)
                safe_label = html.escape(label)

                st.markdown(
                    f'<div class="fanme-nav-active">'
                    f'<span class="fanme-nav-active-icon">{safe_icon}</span>'
                    f'<span class="fanme-nav-active-label">{safe_label}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.page_link(
                    page,
                    label=label,
                    icon=icon,
                    use_container_width=True,
                )

    st.divider()