"""The in-transit plan's inputs and their sources (application/lng_in_transit.py), audited.

One cargo, one boil-off: the in-transit plan and the disruption engine read the same rate.
Before the fix the cargo plan read the Confirmation Notice's boil-off only (then the approved
assumption, then the desk standard 0.10 %/day) while the disruption engine read the voyage
terms only, so a cargo whose voyage terms held 0.20 %/day showed 984,041.7 MWh at the ETA on
its plan and 968,083.3 MWh in its disruption options: 1,000,000 MWh loaded, 15.958 days
from loading to the ETA, 1,000,000 x (1 - 0.0010 x 15.958) against 1,000,000 x (1 - 0.0020 x
15.958).
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from eurogas_nexus.application import lng_disruption, lng_in_transit
from eurogas_nexus.db.models import LngCargoRecord, LngVoyageTermsRecord
from tests.api.test_wave4_cargo_whatif_and_auth import _setup_lng


def test_plan_and_disruption_use_the_voyage_terms_boil_off(tmp_path, monkeypatch) -> None:
    engine, _who, now = _setup_lng(tmp_path, monkeypatch)
    with Session(engine) as session:
        terms = session.get(LngVoyageTermsRecord, "demo-lng-a")
        terms.boil_off_pct_per_day = 0.20
        session.commit()

        plan = lng_in_transit.cargo_plan(session, "demo-lng-a", now=now)
        source = next(item["source"] for item in plan["inputs"] if item["input"] == "boil-off")
        assert source.startswith("voyage terms")
        loaded = plan["cargo"]["loaded_mwh"]
        days = (
            lng_in_transit._instant(plan["cargo"]["eta_utc"])
            - lng_in_transit._instant(plan["cargo"]["departed_at_utc"])
        ).total_seconds() / 86400
        assert plan["plan"]["energy_at_eta_mwh"] == pytest.approx(
            loaded * (1 - 0.0020 * days), abs=0.1
        )

        book_id = session.get(LngCargoRecord, "demo-lng-a").book_id
        book = lng_disruption.load_book(session, book_id, now=now)
        supply = next(s for s in book.portfolio.supplies if s.supply_id == "demo-lng-a")
        cargo, _ = lng_in_transit._inputs(
            session,
            lng_in_transit._state(*lng_in_transit._cargo_rows(session, "demo-lng-a"), now),
            now=now,
            **lng_in_transit.cargo_boil_off(session, "demo-lng-a"),
        )
        gik = cargo.slot.gas_in_kind_pct if cargo.slot is not None else 0.0
        assert supply.energy_mwh == pytest.approx(
            plan["plan"]["energy_at_eta_mwh"] * (1 - gik / 100), abs=0.1
        )
        assert supply.boil_off_mwh_per_day == pytest.approx(loaded * 0.0020)


def test_the_plan_says_its_laytime_and_demurrage_rate_are_typed(tmp_path, monkeypatch) -> None:
    """The plan's demurrage ran on the request's laytime (36 h unless given) and rate, with
    no input line saying either was typed or a default."""

    engine, _who, now = _setup_lng(tmp_path, monkeypatch)
    with Session(engine) as session:
        plan = lng_in_transit.cargo_plan(session, "demo-lng-a", now=now)
        lines = {item["input"]: item["source"] for item in plan["inputs"]}
        assert lines["laytime"] == "typed: 36 h (the default when none is given)"
        assert lines["demurrage rate"].startswith("none given")
        typed = lng_in_transit.cargo_plan(
            session, "demo-lng-a", now=now, laytime_hours=24.0, demurrage_per_day=80_000.0
        )
        lines = {item["input"]: item["source"] for item in typed["inputs"]}
        assert lines["laytime"] == "typed: 24 h"
        assert lines["demurrage rate"].startswith("typed: 80,000 per day")
