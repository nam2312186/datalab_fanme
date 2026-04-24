from __future__ import annotations

import pandas as pd

from src.connectors.duckdb_client import get_duckdb_connection
from src.utils.logger import get_logger

logger = get_logger(__name__)


def write_table(df: pd.DataFrame, table_name: str) -> None:
    con = get_duckdb_connection()
    try:
        con.register("tmp_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM tmp_df")
        logger.info("DuckDB table replaced: %s | rows=%s", table_name, len(df))
    finally:
        con.close()
