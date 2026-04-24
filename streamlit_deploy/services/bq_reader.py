from __future__ import annotations

import os

import pandas as pd
import streamlit as st
from google.cloud import bigquery


def reporting_project_id() -> str:
    return os.getenv("REPORTING_GCP_PROJECT_ID", os.getenv("GCP_PROJECT_ID", "fanme-data-warehouse"))


def reporting_dataset_id() -> str:
    return os.getenv("REPORTING_BQ_DATASET", "fanme_admin_reporting")


def table_fqn(table_name: str) -> str:
    return f"`{reporting_project_id()}.{reporting_dataset_id()}.{table_name}`"


@st.cache_resource
def get_bq_client() -> bigquery.Client:
    return bigquery.Client(project=reporting_project_id())


@st.cache_data(ttl=int(os.getenv("STREAMLIT_CACHE_TTL_SECONDS", "3600")))
def run_bq_query(sql: str) -> pd.DataFrame:
    client = get_bq_client()
    job = client.query(sql)
    return job.result().to_dataframe(create_bqstorage_client=False)