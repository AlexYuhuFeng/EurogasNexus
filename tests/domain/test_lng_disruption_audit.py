"""Audit of the disruption engine's arithmetic (domain/lng/disruption.py)."""

from __future__ import annotations

from datetime import date

import pytest

from eurogas_nexus.domain.lng.disruption import Supply, _arrival_at


@pytest.mark.parametrize(
    ("extra_days", "arrival"),
    [
        (0.4, date(2027, 1, 10)),
        (0.5, date(2027, 1, 11)),
        (1.5, date(2027, 1, 12)),
        (2.5, date(2027, 1, 13)),
        (-0.5, date(2027, 1, 9)),
        (-2.5, date(2027, 1, 7)),
    ],
)
def test_sailing_difference_rounds_half_days_one_way(extra_days: float, arrival: date) -> None:
    """Python's round() took halves to the even day: +0.5 arrived the same day, +2.5 two
    days later and +1.5 also two days later."""

    cargo = Supply("c1", "c1", energy_mwh=1.0, arrival=date(2027, 1, 10), terminal="A")
    assert _arrival_at(cargo, "B", {"A": 0.0, "B": extra_days}) == arrival
