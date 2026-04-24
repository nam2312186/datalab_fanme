from __future__ import annotations

import logging
import pandas as pd

from src.sync.bigquery.export_helpers import (
    export_dataframe_to_raw,
    export_query_to_tenant_raw,
    get_items_table_fqn,
    get_tenant_ids,
)

logger = logging.getLogger(__name__)


ITEMS_COLUMNS = [
    "tenant_id",
    "date",
    "item_id",
    "item_name",
    "items_purchased",
    "item_revenue",
    "purchases",
]


def build_items_sql(tenant_id: str, items_fqn: str) -> str:
    return f"""
    SELECT
        '{tenant_id}' AS tenant_id,
        date,
        CAST(item_id AS STRING) AS item_id,
        CAST(item_name AS STRING) AS item_name,
        CAST(items_purchased AS FLOAT64) AS items_purchased,
        CAST(item_revenue AS FLOAT64) AS item_revenue,
        CAST(purchases AS FLOAT64) AS purchases
    FROM {items_fqn}
    ORDER BY date, item_name
    """


def export_items_for_tenant(tenant_id: str) -> None:
    items_fqn = get_items_table_fqn(tenant_id)

    if not items_fqn:
        logger.warning("[%s] no GA4_ITEMS_TABLE configured -> write empty items raw", tenant_id)
        empty_df = pd.DataFrame(columns=ITEMS_COLUMNS)
        export_dataframe_to_raw(empty_df, tenant_id, "items")
        return

    export_query_to_tenant_raw(
        sql=build_items_sql(tenant_id, items_fqn),
        tenant_id=tenant_id,
        file_stem="items",
        empty_columns=ITEMS_COLUMNS,
    )


def export_all_tenants_items() -> None:
    for tenant_id in get_tenant_ids():
        export_items_for_tenant(tenant_id)
        logger.info("[%s] export items dataset done", tenant_id)