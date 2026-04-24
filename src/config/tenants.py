from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class TenantConfig:
    tenant_id: str
    master_table: str
    items_table: str | None = None


def _default_tenants() -> list[TenantConfig]:
    return [
        TenantConfig(
            tenant_id="jukysan",
            master_table=os.getenv("GA4_MASTER_TABLE_JUKYSAN", "jukysan_master"),
            items_table=os.getenv("GA4_ITEMS_TABLE_JUKYSAN") or None,
        ),
        TenantConfig(
            tenant_id="anhsangaza",
            master_table=os.getenv("GA4_MASTER_TABLE_ANHSANGAZA", "anhsangaza_master"),
            items_table=os.getenv("GA4_ITEMS_TABLE_ANHSANGAZA") or None,
        ),
    ]


def get_tenants() -> List[TenantConfig]:
    requested = {
        item.strip()
        for item in os.getenv("GA4_TENANTS", "jukysan,anhsangaza").split(",")
        if item.strip()
    }
    return [tenant for tenant in _default_tenants() if tenant.tenant_id in requested]
