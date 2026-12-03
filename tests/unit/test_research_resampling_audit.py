"""Carry-forward fills a gap with the last observed value, never with the gap's placeholder."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from eurogas_nexus.domain.research.resampling import (
    MissingDataPolicy,
    ResampledValue,
    ResamplingPolicy,
    bounded_resample,
)

BASE = datetime(2026, 1, 1, 6, tzinfo=UTC)
POLICY = ResamplingPolicy(
    semantic_type="market_price",
    carry_forward_policy=MissingDataPolicy.CARRY_FORWARD,
    missing_data_policy=MissingDataPolicy.CARRY_FORWARD,
    maximum_carry_seconds=7200,
)


def test_carry_forward_uses_last_observed_value_and_its_age() -> None:
    observed = ResampledValue(timestamp=BASE, value=10.0, is_observed=True)
    gap = ResampledValue(timestamp=BASE + timedelta(hours=1), value=0.0, is_observed=False)

    (filled,) = bounded_resample([observed, gap], [BASE + timedelta(hours=1, minutes=30)], POLICY)

    assert filled is not None
    assert filled.value == 10.0  # was 0.0, the gap marker's placeholder
    assert filled.source_age_seconds == 5400.0  # 90 min from the observation, not 30 from the gap
    assert filled.is_imputed is True and filled.quality_state == "FORWARD_FILLED"


def test_carry_forward_never_fabricates_from_placeholders_alone() -> None:
    gap = ResampledValue(timestamp=BASE, value=0.0, is_observed=False)
    assert bounded_resample([gap], [BASE + timedelta(minutes=30)], POLICY) == [None]


def test_carry_forward_respects_the_bound_for_the_observed_source() -> None:
    old = ResampledValue(timestamp=BASE - timedelta(hours=3), value=10.0, is_observed=True)
    gap = ResampledValue(timestamp=BASE, value=0.0, is_observed=False)
    assert bounded_resample([old, gap], [BASE + timedelta(minutes=30)], POLICY) == [None]


def test_naive_and_aware_timestamps_compare_in_utc_across_dst() -> None:
    """31 Mar 2026 is CEST; an aware 08:00+02:00 record is 06:00 UTC and is selected
    for a naive 06:30 (UTC) origin."""

    from zoneinfo import ZoneInfo

    record = ResampledValue(
        timestamp=datetime(2026, 3, 31, 8, tzinfo=ZoneInfo("Europe/Berlin")),
        value=7.0,
        is_observed=True,
    )
    (picked,) = bounded_resample([record], [datetime(2026, 3, 31, 6, 30)], POLICY)
    assert picked is not None and picked.value == 7.0
