"""Resource pool: an allocation's PnL is the volume times the unrounded margin.

The 4-decimal margin was multiplied by the volume: 30.0 - 25.12345 - 1.0 = 3.87655 GBP/MWh
read as 3.8766, so 100,000 MWh/d made 387,660 GBP a day instead of 387,655.
"""

from __future__ import annotations

import pytest

from eurogas_nexus.domain.route_cost.enums import DeliveryMode, SourceResourceType
from eurogas_nexus.domain.route_cost.resource_pool import (
    PortfolioOptimizationScenario,
    PortfolioResource,
    PortfolioSaleOption,
    optimize_resource_pool,
)


def test_allocation_pnl_uses_the_unrounded_margin() -> None:
    result = optimize_resource_pool(
        PortfolioOptimizationScenario(
            portfolio_id="audit",
            annual_financing_rate_pct=0,
            resources=[
                PortfolioResource(
                    resource_id="supply",
                    resource_name="supply",
                    resource_type=SourceResourceType.PIPELINE_IMPORT,
                    delivery_mode=DeliveryMode.PHYSICAL_ENTRY_DELIVERY,
                    location_point_name="NBP",
                    available_quantity_mwh_per_day=100_000,
                    contract_cost_gbp_mwh=25.12345,
                    upstream_payment_lag_days=1,
                    delivery_tolerance_pct=0,
                    nomination_tolerance_pct=0,
                ),
            ],
            sale_options=[
                PortfolioSaleOption(
                    option_id="sale",
                    label="sale",
                    delivery_mode=DeliveryMode.VIRTUAL_HUB_SALE,
                    target_point_name="NBP",
                    sale_price_gbp_mwh=30.0,
                    route_cost_gbp_mwh=1.0,
                    capacity_limit_mwh_per_day=100_000,
                    screen_sale_cash_lag_days=1,
                ),
            ],
        )
    )
    [allocation] = result.allocations
    assert allocation.allocated_quantity_mwh_per_day == 100_000
    assert allocation.net_margin_gbp_mwh == 3.8766
    assert allocation.net_pnl_gbp_per_day == pytest.approx(387_655.0)
