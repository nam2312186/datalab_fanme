from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

from src.connectors.bigquery_client import query_to_dataframe
from src.connectors.parquet_store import write_parquet

logger = logging.getLogger(__name__)


def get_tenant_ids() -> list[str]:
    raw = os.getenv("GA4_TENANTS", "")
    tenants = [x.strip() for x in raw.split(",") if x.strip()]
    return tenants


def get_project_id() -> str:
    return os.getenv("GCP_PROJECT_ID", "fanme-data-warehouse")


def get_dataset_id() -> str:
    return os.getenv("BQ_DATASET", "google_analytics_v4_dwh_v2")


def get_master_table_fqn(tenant_id: str) -> str:
    env_name = f"GA4_MASTER_TABLE_{tenant_id.upper()}"
    table_name = os.getenv(env_name, "").strip()
    if not table_name:
        raise ValueError(f"Missing env {env_name}")
    return f"`{get_project_id()}.{get_dataset_id()}.{table_name}`"


def get_items_table_fqn(tenant_id: str) -> str | None:
    env_name = f"GA4_ITEMS_TABLE_{tenant_id.upper()}"
    table_name = os.getenv(env_name, "").strip()
    if not table_name:
        return None
    return f"`{get_project_id()}.{get_dataset_id()}.{table_name}`"


def raw_base_dir() -> Path:
    base = Path(os.getenv("GA4_LOCAL_DATA_DIR", "./data"))
    return base / "raw" / "ga4"


def tenant_raw_dir(tenant_id: str) -> Path:
    path = raw_base_dir() / tenant_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def export_dataframe_to_raw(df: pd.DataFrame, tenant_id: str, file_stem: str) -> None:
    out_dir = tenant_raw_dir(tenant_id)

    parquet_path = out_dir / f"{file_stem}.parquet"
    csv_path = out_dir / f"{file_stem}.csv"

    write_parquet(df, parquet_path)
    df.to_csv(csv_path, index=False)

    logger.info("[%s] wrote %s | rows=%s | parquet=%s | csv=%s", tenant_id, file_stem, len(df), parquet_path, csv_path)


def export_query_to_tenant_raw(
    sql: str,
    tenant_id: str,
    file_stem: str,
    empty_columns: list[str] | None = None,
) -> pd.DataFrame:
    logger.info("[%s] export %s", tenant_id, file_stem)
    df = query_to_dataframe(sql)

    if df is None or df.empty:
        df = pd.DataFrame(columns=empty_columns or [])

    export_dataframe_to_raw(df, tenant_id, file_stem)
    return df