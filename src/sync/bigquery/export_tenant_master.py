from __future__ import annotations

import logging

from src.sync.bigquery.export_helpers import (
    export_query_to_tenant_raw,
    get_master_table_fqn,
    get_tenant_ids,
)

logger = logging.getLogger(__name__)


DAILY_SUMMARY_COLUMNS = [
    "tenant_id",
    "date",
    "engaged_sessions",
    "active_users",
    "screen_page_views",
    "total_users",
    "sessions",
    "average_session_duration",
    "new_users",
    "event_count",
    "engagement_rate",
    "key_events",
    "total_revenue",
]

EVENTS_COLUMNS = [
    "tenant_id",
    "date",
    "event_name",
    "event_count",
    "total_users",
    "event_count_per_user",
    "total_revenue",
]

PAGES_COLUMNS = [
    "tenant_id",
    "date",
    "page_path",
    "screen_page_views",
    "active_users",
    "screen_page_views_per_user",
    "average_engagement_time",
    "event_count",
    "key_events",
    "total_revenue",
]


def build_daily_summary_sql(tenant_id: str, master_fqn: str) -> str:
    return f"""
    SELECT
        '{tenant_id}' AS tenant_id,
        date,

        COALESCE(
            CAST(daily_metrics.engagedSessions AS FLOAT64),
            0
        ) AS engaged_sessions,

        COALESCE(
            CAST(daily_metrics.activeUsers AS FLOAT64),
            (
                SELECT MAX(CAST(e.totalUsers AS FLOAT64))
                FROM UNNEST(events) e
            ),
            (
                SELECT MAX(CAST(p.activeUsers AS FLOAT64))
                FROM UNNEST(pages) p
            ),
            0
        ) AS active_users,

        COALESCE(
            CAST(daily_metrics.screenPageViews AS FLOAT64),
            (
                SELECT SUM(CAST(p.screenPageViews AS FLOAT64))
                FROM UNNEST(pages) p
            ),
            0
        ) AS screen_page_views,

        COALESCE(
            CAST(daily_metrics.totalUsers AS FLOAT64),
            (
                SELECT MAX(CAST(e.totalUsers AS FLOAT64))
                FROM UNNEST(events) e
            ),
            0
        ) AS total_users,

        COALESCE(
            CAST(daily_metrics.sessions AS FLOAT64),
            0
        ) AS sessions,

        COALESCE(
            CAST(daily_metrics.averageSessionDuration AS FLOAT64),
            0
        ) AS average_session_duration,

        COALESCE(
            CAST(daily_metrics.newUsers AS FLOAT64),
            (
                SELECT SUM(CAST(e.eventCount AS FLOAT64))
                FROM UNNEST(events) e
                WHERE LOWER(e.eventName) IN ('first_open', 'first_visit', 'sign_up', 'join_artist_page')
            ),
            0
        ) AS new_users,

        COALESCE(
            CAST(daily_metrics.eventCount AS FLOAT64),
            (
                SELECT SUM(CAST(e.eventCount AS FLOAT64))
                FROM UNNEST(events) e
            ),
            0
        ) AS event_count,

        COALESCE(
            CAST(daily_metrics.engagementRate AS FLOAT64),
            0
        ) AS engagement_rate,

        COALESCE(
            CAST(daily_metrics.keyEvents AS FLOAT64),
            0
        ) AS key_events,

        COALESCE(
            CAST(daily_metrics.totalRevenue AS FLOAT64),
            (
                SELECT SUM(CAST(e.totalRevenue AS FLOAT64))
                FROM UNNEST(events) e
                WHERE LOWER(e.eventName) = 'purchase'
            ),
            0
        ) AS total_revenue

    FROM {master_fqn}
    ORDER BY date
    """


def build_events_sql(tenant_id: str, master_fqn: str) -> str:
    return f"""
    SELECT
        '{tenant_id}' AS tenant_id,
        m.date AS date,
        LOWER(e.eventName) AS event_name,
        CAST(e.eventCount AS FLOAT64) AS event_count,
        CAST(e.totalUsers AS FLOAT64) AS total_users,
        CAST(e.eventCountPerUser AS FLOAT64) AS event_count_per_user,
        CAST(e.totalRevenue AS FLOAT64) AS total_revenue
    FROM {master_fqn} AS m,
    UNNEST(m.events) AS e
    ORDER BY date, event_name
    """


def build_pages_sql(tenant_id: str, master_fqn: str) -> str:
    return f"""
    SELECT
        '{tenant_id}' AS tenant_id,
        m.date AS date,
        COALESCE(p.unifiedPagePathScreen, '(not set)') AS page_path,
        CAST(p.screenPageViews AS FLOAT64) AS screen_page_views,
        CAST(p.activeUsers AS FLOAT64) AS active_users,
        CAST(p.screenPageViewsPerUser AS FLOAT64) AS screen_page_views_per_user,
        CAST(p.averageEngagementTime AS FLOAT64) AS average_engagement_time,
        CAST(p.eventCount AS FLOAT64) AS event_count,
        CAST(p.keyEvents AS FLOAT64) AS key_events,
        CAST(p.totalRevenue AS FLOAT64) AS total_revenue
    FROM {master_fqn} AS m,
    UNNEST(m.pages) AS p
    ORDER BY date, page_path
    """


def export_master_for_tenant(tenant_id: str) -> None:
    master_fqn = get_master_table_fqn(tenant_id)

    export_query_to_tenant_raw(
        sql=build_daily_summary_sql(tenant_id, master_fqn),
        tenant_id=tenant_id,
        file_stem="daily_summary",
        empty_columns=DAILY_SUMMARY_COLUMNS,
    )

    export_query_to_tenant_raw(
        sql=build_events_sql(tenant_id, master_fqn),
        tenant_id=tenant_id,
        file_stem="events",
        empty_columns=EVENTS_COLUMNS,
    )

    export_query_to_tenant_raw(
        sql=build_pages_sql(tenant_id, master_fqn),
        tenant_id=tenant_id,
        file_stem="pages",
        empty_columns=PAGES_COLUMNS,
    )


def export_all_tenants_master() -> None:
    for tenant_id in get_tenant_ids():
        export_master_for_tenant(tenant_id)
        logger.info("[%s] export master datasets done", tenant_id)