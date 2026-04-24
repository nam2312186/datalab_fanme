from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from src.utils.logger import get_logger

logger = get_logger(__name__)


def _normalize_dataframe_for_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert unsupported extension dtypes (ví dụ dbdate từ BigQuery)
    sang kiểu pandas/pyarrow dễ đọc lại hơn.
    """
    if df is None:
        return pd.DataFrame()

    out = df.copy()

    for col in out.columns:
        dtype_name = str(out[col].dtype).lower()

        # BigQuery DATE đôi khi về dạng dbdate -> chuẩn hoá thành datetime64[ns]
        if dtype_name == "dbdate":
            out[col] = pd.to_datetime(out[col], errors="coerce")

    return out


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    safe_df = _normalize_dataframe_for_parquet(df)
    safe_df.to_parquet(path, index=False)

    logger.info("Saved parquet: %s | rows=%s", path, len(safe_df))


def read_parquet(path: Path) -> pd.DataFrame:
    """
    Đọc parquet nhưng bỏ qua pandas metadata cũ để tránh lỗi:
    TypeError: data type 'dbdate' not understood
    """
    table = pq.read_table(path)
    df = table.to_pandas(ignore_metadata=True)
    return df


def write_empty_parquet(columns: list[str], path: Path) -> None:
    write_parquet(pd.DataFrame(columns=columns), path)