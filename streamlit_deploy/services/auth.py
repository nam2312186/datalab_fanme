from __future__ import annotations

import hashlib
import hmac
import os
import time

import streamlit as st


SESSION_SCOPE_KEY = "_embed_scope"
SESSION_EXP_KEY = "_embed_exp"
SESSION_SIG_KEY = "_embed_sig"


def _active_artists() -> list[str]:
    raw = os.getenv("ACTIVE_ARTISTS", "jukysan,anhsangaza")
    return [x.strip() for x in raw.split(",") if x.strip()]


def _allowed_scopes() -> list[str]:
    return ["admin", *_active_artists()]


def _default_scope() -> str:
    return os.getenv("DEFAULT_SCOPE", "admin")


def _secret() -> str:
    return os.getenv("EMBED_SIGNING_SECRET", "")


def _allow_unsigned_local() -> bool:
    return os.getenv("EMBED_ALLOW_UNSIGNED_LOCAL", "true").lower() == "true"


def _app_env() -> str:
    return os.getenv("APP_ENV", "local").lower()


def _normalize_scope(scope: str | None) -> str:
    scope = (scope or "").strip()
    if scope in _allowed_scopes():
        return scope
    return _default_scope()


def _build_signature(scope: str, exp: int, secret: str) -> str:
    payload = f"scope={scope}&exp={exp}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def _save_auth_to_session(scope: str, exp: str = "", sig: str = "") -> None:
    st.session_state[SESSION_SCOPE_KEY] = scope
    st.session_state[SESSION_EXP_KEY] = exp
    st.session_state[SESSION_SIG_KEY] = sig


def _restore_auth_from_session_to_query_params() -> tuple[str, str, str]:
    scope = str(st.session_state.get(SESSION_SCOPE_KEY, "")).strip()
    exp = str(st.session_state.get(SESSION_EXP_KEY, "")).strip()
    sig = str(st.session_state.get(SESSION_SIG_KEY, "")).strip()

    if scope:
        st.query_params["scope"] = scope
    if exp:
        st.query_params["exp"] = exp
    if sig:
        st.query_params["sig"] = sig

    return scope, exp, sig


def resolve_scope() -> str:
    qp = st.query_params

    scope = str(qp.get("scope", "")).strip()
    exp_raw = str(qp.get("exp", "")).strip()
    sig = str(qp.get("sig", "")).strip()

    # Nếu đổi page mà query params bị mất thì restore từ session
    if not scope:
        scope, exp_raw, sig = _restore_auth_from_session_to_query_params()

    # Local mode: cho phép unsigned
    if _app_env() != "prod" and _allow_unsigned_local():
        scope = _normalize_scope(scope or _default_scope())
        st.query_params["scope"] = scope
        _save_auth_to_session(scope, exp_raw, sig)
        return scope

    # Production mode: bắt buộc signed params
    if not _secret():
        st.error("Missing EMBED_SIGNING_SECRET.")
        st.stop()

    scope = _normalize_scope(scope)
    if scope not in _allowed_scopes():
        st.error("Invalid scope.")
        st.stop()

    if not exp_raw or not sig:
        st.error("Missing signed embed parameters.")
        st.stop()

    try:
        exp = int(exp_raw)
    except Exception:
        st.error("Invalid exp.")
        st.stop()

    if exp < int(time.time()):
        st.error("Embed link has expired.")
        st.stop()

    expected_sig = _build_signature(scope, exp, _secret())
    if not hmac.compare_digest(expected_sig, sig):
        st.error("Invalid embed signature.")
        st.stop()

    # Lưu lại để các page khác không bị rớt về admin
    st.query_params["scope"] = scope
    st.query_params["exp"] = exp_raw
    st.query_params["sig"] = sig
    _save_auth_to_session(scope, exp_raw, sig)

    return scope