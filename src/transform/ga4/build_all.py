from __future__ import annotations

from src.config.settings import MART_DIR, ensure_local_dirs
from src.load.write_duckdb import write_table
from src.load.write_parquet import write_mart
from src.transform.ga4.marts.mart_tenant_audience import (
    OUTPUT_FILENAME as AUDIENCE_FILENAME,
    OUTPUT_TABLE as AUDIENCE_TABLE,
    build_audience_daily,
)
from src.transform.ga4.marts.mart_tenant_engagement import (
    OUTPUT_FILENAME as ENGAGEMENT_FILENAME,
    OUTPUT_TABLE as ENGAGEMENT_TABLE,
    build_engagement_daily,
)
from src.transform.ga4.marts.mart_tenant_revenue import (
    OUTPUT_FILENAME as REVENUE_FILENAME,
    OUTPUT_TABLE as REVENUE_TABLE,
    build_revenue_daily,
)
from src.transform.ga4.marts.mart_tenant_snapshot import (
    OUTPUT_FILENAME as SNAPSHOT_FILENAME,
    OUTPUT_TABLE as SNAPSHOT_TABLE,
    build_tenant_snapshot,
)
from src.transform.ga4.marts.mart_top_items import (
    OUTPUT_FILENAME as TOP_ITEMS_FILENAME,
    OUTPUT_TABLE as TOP_ITEMS_TABLE,
    build_top_items_monthly,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def build_all_marts() -> None:
    ensure_local_dirs()

    audience_daily = build_audience_daily()
    logger.info("audience_daily rows=%s", len(audience_daily))

    revenue_daily = build_revenue_daily()
    logger.info("revenue_daily rows=%s", len(revenue_daily))

    engagement_daily = build_engagement_daily()
    logger.info("engagement_daily rows=%s", len(engagement_daily))

    top_items_monthly = build_top_items_monthly()
    logger.info("top_items_monthly rows=%s", len(top_items_monthly))

    snapshot = build_tenant_snapshot(
        audience_daily=audience_daily,
        revenue_daily=revenue_daily,
        engagement_daily=engagement_daily,
        top_items_monthly=top_items_monthly,
    )
    logger.info("snapshot rows=%s", len(snapshot))

    datasets = [
        (audience_daily, AUDIENCE_TABLE, AUDIENCE_FILENAME),
        (revenue_daily, REVENUE_TABLE, REVENUE_FILENAME),
        (engagement_daily, ENGAGEMENT_TABLE, ENGAGEMENT_FILENAME),
        (top_items_monthly, TOP_ITEMS_TABLE, TOP_ITEMS_FILENAME),
        (snapshot, SNAPSHOT_TABLE, SNAPSHOT_FILENAME),
    ]

    for df, table_name, filename in datasets:
        write_mart(df, MART_DIR / filename)
        write_table(df, table_name)

    logger.info("All marts built successfully.")


if __name__ == "__main__":
    build_all_marts()