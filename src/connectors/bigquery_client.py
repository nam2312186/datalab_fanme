from __future__ import annotations

import pandas as pd
from google.cloud import bigquery

from src.config.settings import GCP_PROJECT_ID
from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_bigquery_client() -> bigquery.Client:
    return bigquery.Client(project=GCP_PROJECT_ID)


def query_to_dataframe(sql: str) -> pd.DataFrame:
    client = get_bigquery_client()
    logger.info("Running BigQuery query...")

    job = client.query(sql)
    result = job.result()

    # Quan trọng:
    # Tắt BigQuery Storage API để không cần quyền
    # bigquery.readsessions.create
    df = result.to_dataframe(create_bqstorage_client=False)

    logger.info("Query done. rows=%s cols=%s", len(df), list(df.columns))
    return df


def table_exists(table_fqn: str) -> bool:
    client = get_bigquery_client()
    try:
        client.get_table(table_fqn)
        return True
    except Exception:
        return False