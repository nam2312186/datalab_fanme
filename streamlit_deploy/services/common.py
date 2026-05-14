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
        }
        .responsive-metric-card {
            border: 1px solid rgba(128, 128, 128, 0.20);
            border-radius: 0.9rem;
            background: linear-gradient(180deg, rgba(255, 255, 255, 0.06), rgba(255, 255, 255, 0.03));
            padding: 1rem 1rem 0.95rem;
            min-height: 120px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-sizing: border-box;
            position: relative;
            overflow: hidden;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.05);
        }
        .responsive-metric-card::before {
            content: "";
            position: absolute;
            inset: 0 auto auto 0;
            height: 4px;
            width: 100%;
            background: var(--metric-accent, rgba(128, 128, 128, 0.35));
        }
        .responsive-metric-card.tone-audience {
            --metric-accent: linear-gradient(90deg, #4f8cff 0%, #7bb6ff 100%);
        }
        .responsive-metric-card.tone-revenue {
            --metric-accent: linear-gradient(90deg, #f59e0b 0%, #fbbf24 100%);
        }
        .responsive-metric-card.tone-engagement {
            --metric-accent: linear-gradient(90deg, #10b981 0%, #34d399 100%);
        }
        .responsive-metric-card.tone-neutral {
            --metric-accent: linear-gradient(90deg, #94a3b8 0%, #cbd5e1 100%);
        }
        .responsive-metric-label {
            font-size: 0.92rem;
            line-height: 1.35;
            color: rgba(128, 128, 128, 0.95);
            font-weight: 600;
            white-space: normal;
            overflow-wrap: anywhere;
            word-break: break-word;
            margin-bottom: 0.55rem;
        }
        .responsive-metric-value {
            font-size: clamp(1.5rem, 2.8vw, 2.35rem);
            line-height: 1.1;
            font-weight: 700;
            color: inherit;
            white-space: normal;
            overflow-wrap: anywhere;
            word-break: break-word;
        }
        .responsive-metric-trend {
            font-size: 0.9rem;
            line-height: 1.2;
            margin-top: 0.45rem;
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
        tone = str(item.get("tone", "neutral")).strip() or "neutral"
        trend_html = ""
        if trend not in (None, ""):
            trend_html = f'<div class="responsive-metric-trend">{html.escape(str(trend))}</div>'

        cards.append(
            f"<div class='responsive-metric-card tone-{html.escape(tone)}'>"
            f"<div class='responsive-metric-label'>{label}</div>"
            f"<div class='responsive-metric-value'>{value}</div>"
            f"{trend_html}"
            "</div>"
        )

    st.markdown(
        f"<div class='responsive-metric-grid'>{''.join(cards)}</div>",
        unsafe_allow_html=True,
    )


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
    """
    Returns:
      selected_view: one of ["all", "jukysan", "anhsangaza"] or actual scope for non-admin
      effective_scope: "admin" when selected_view == "all", otherwise selected tenant scope
    """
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