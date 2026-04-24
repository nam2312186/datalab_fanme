from __future__ import annotations

import os
from pathlib import Path


def _parse_env_file(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    if not env_path.exists():
        return values

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]

        values[key] = value

    return values


def init_streamlit_deploy_env() -> None:
    project_root = Path(__file__).resolve().parents[1]

    # Ưu tiên file local riêng cho streamlit deploy
    candidates = [
        project_root / ".env.streamlit_deploy.local",
        project_root / ".env.streamlit_deploy",
    ]

    loaded: dict[str, str] = {}
    for env_file in candidates:
        loaded = _parse_env_file(env_file)
        if loaded:
            break

    for key, value in loaded.items():
        os.environ.setdefault(key, value)

    # Default local values nếu chưa có env file
    os.environ.setdefault("APP_ENV", "local")
    os.environ.setdefault("EMBED_ALLOW_UNSIGNED_LOCAL", "true")
    os.environ.setdefault("DEFAULT_SCOPE", "admin")
    os.environ.setdefault("ACTIVE_ARTISTS", "jukysan,anhsangaza")
    os.environ.setdefault("REPORTING_GCP_PROJECT_ID", "fanme-data-warehouse")
    os.environ.setdefault("REPORTING_BQ_DATASET", "fanme_admin_reporting")
    os.environ.setdefault("STREAMLIT_AUTO_REFRESH_MS", "3600000")
    os.environ.setdefault("STREAMLIT_CACHE_TTL_SECONDS", "3600")

    # Tự set key local nếu chưa export ngoài terminal
    local_key = project_root / "airflow-docker" / "keys" / "dwh-key.json"
    if "GOOGLE_APPLICATION_CREDENTIALS" not in os.environ and local_key.exists():
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(local_key)