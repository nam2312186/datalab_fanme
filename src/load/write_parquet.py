from __future__ import annotations

from pathlib import Path
import pandas as pd

from src.connectors.parquet_store import write_parquet


def write_mart(df: pd.DataFrame, output_path: Path) -> None:
    write_parquet(df, output_path)
