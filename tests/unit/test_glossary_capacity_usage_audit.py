"""Capacity usage divides flow and capacity in the same unit."""

from datetime import UTC, datetime

from eurogas_nexus.domain.analysis.contracts import AnalysisSnapshot
from eurogas_nexus.domain.analysis.glossary_context import _capacity_usage

FLOW = {"point_key": "P1", "direction": "entry", "period_start_utc": "2026-01-01T05:00:00+00:00",
        "period_end_utc": "2026-01-02T05:00:00+00:00"}


def _usage(flow: dict, capacity: dict):
    snapshot = AnalysisSnapshot(snapshot_id="s", source="test", ontology={},
                                created_at_utc=datetime(2026, 1, 1, tzinfo=UTC),
                                flow_observations=[{**FLOW, **flow}],
                                capacity_context=[{"point_key": "P1", **capacity}])
    return _capacity_usage(snapshot, ["P1"])


def test_mwh_flow_against_mcm_capacity() -> None:
    """52,750 MWh/d over 10 mcm/d x 10,550 MWh/mcm = 50 %, not 527,500 %."""

    usage = _usage({"flow_mwh_per_day": 52_750.0}, {"capacity_mcm_d": 10.0})
    assert usage["usage_pct"] == 50.0
    assert usage["capacity"] == 105_500.0
    assert "10,550" in usage["conversion_assumption"]


def test_same_unit_paths_are_unchanged() -> None:
    assert _usage({"flow_mwh_per_day": 600.0}, {"capacity_mwh_per_day": 800.0})["usage_pct"] == 75.0
    assert _usage({"flow_mcm_d": 3.0}, {"capacity_mcm_d": 4.0})["usage_pct"] == 75.0
    converted = _usage({"flow_mcm_d": 1.0}, {"capacity_mwh_per_day": 21_100.0})
    assert converted["usage_pct"] == 50.0
