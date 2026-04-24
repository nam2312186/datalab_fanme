from __future__ import annotations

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