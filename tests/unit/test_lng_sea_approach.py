"""Which grid cell stands for a terminal: its position, the nearest ocean cell, and what is
stored and read back (rules 17, 19). Terminals, coasts, positions and publications are invented.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eurogas_nexus.application import lng_sea_capture as capture
from eurogas_nexus.application import lng_sea_conditions as sea
from eurogas_nexus.application import lng_terminal_marine_rules as rules
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import LngTerminalTermsRecord, ReferenceNode
from eurogas_nexus.db.models.research import ForecastObservationRecord
from eurogas_nexus.ingestion.ecmwf_sea_cell import WAVE_SHORT_NAMES, search_sea_cell
from tests.support.ecmwf_sea import scalar_field

NOW = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
RUN = date(2026, 12, 18)
GATE = "gate-terminal"
ENTSOG_GATE = (51.894, 3.8548)


class SeaClient:
    """Serves synthetic fields from an invented grid; ``land(lat, lon)`` marks wave land cells.
    The wave search is the real one, applied to the grid, as the decoder applies it."""

    def __init__(self, land, wind: float = 4.0) -> None:
        self.land = land
        self.wind = wind
        self.decoded: dict[str, object] = {}
        self.requests: list[tuple[str, dict[str, tuple[float, float]]]] = []

    def lookup(self, lat: float, lon: float):
        cell = (round(lat * 4) / 4, round(lon * 4) / 4)
        return cell[0], cell[1], None if self.land(*cell) else 1.1

    def retrieve(self, request):
        points = {loc.point_id.removeprefix("sea-"): (loc.latitude, loc.longitude)
                  for loc in request.locations}
        self.requests.append((request.parameter, dict(points)))
        searches = None
        if request.parameter in WAVE_SHORT_NAMES:
            searches = {
                k: search_sea_cell(lat, lon, self.lookup) for k, (lat, lon) in points.items()
            }

        def value(key: str, _step: int) -> float | None:
            if searches is not None:
                return searches[key].value
            return self.wind

        field, decoded = scalar_field(
            request.parameter, request.run_date, request.cycle_hour, request.step_hours, points,
            value, receipt=NOW, searches=searches,
        )
        self.decoded[field.grib_sha256] = decoded
        return field

    def decode_scalar(self, field):
        return self.decoded[field.grib_sha256]


def _capture(session, client, steps=(12, 15), now=NOW):
    return capture.capture_sea_run(
        session, client=client, decoder=client, run_date=RUN, cycle_hour=0, now=now, steps=steps
    )


@pytest.fixture
def session(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'approach.sqlite').as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(
            ReferenceNode(
                id="entsog-lng-00027", name="Gate (synthetic)", node_type="lng", country="NL",
                lat=ENTSOG_GATE[0], lon=ENTSOG_GATE[1], source_system="ENTSOG",
                source_record_id="LNG-00027", data_quality="published",
            )
        )
        db.add(
            LngTerminalTermsRecord(
                terminal_id=GATE, name="Gate (synthetic)", country="NL", hub="TTF",
                regas_tariff_per_mwh=0.95, source_note="invented", updated_by="desk",
                updated_at_utc=NOW,
            )
        )
        db.flush()
        yield db


def _north_is_land(lat: float, _lon: float) -> bool:
    return lat >= 52.0  # the Gate position's own cell (52.0, 3.75) is land; the sea lies south


def _rows(session, name: str):
    return session.scalars(
        select(ForecastObservationRecord).where(ForecastObservationRecord.series_id.like(f"%:{name}"))
    ).all()


def test_a_land_wave_cell_is_replaced_by_the_nearest_sea_cell_and_the_wind_follows(session) -> None:
    client = SeaClient(_north_is_land)
    report = _capture(session, client)
    assert report["failed"] == [] and report["approach"] == {GATE: "found"}
    waves = next(points for parameter, points in client.requests if parameter == "swh")
    winds = next(points for parameter, points in client.requests if parameter == "10u")
    assert waves[GATE] == ENTSOG_GATE  # the wave is requested at the position; the decoder searches
    assert winds[GATE] == (51.75, 3.75)  # the wind is read at the sea cell the wave was
    for name in ("swh", "10u"):
        for row in _rows(session, name):
            if ":gate-terminal:" not in row.series_id:
                continue
            assert (row.provenance["grid_cell"]["latitude"],
                    row.provenance["grid_cell"]["longitude"]) == (51.75, 3.75)
            approach = row.provenance["approach"]
            assert approach["state"] == "found" and approach["ring"] == 1
            assert approach["basis"].startswith("nearest sea cell to ENTSOG reference network")
            assert approach["position"]["origin"] == "entsog"
            assert approach["position"]["latitude"] == ENTSOG_GATE[0]
            assert row.provenance["requested"] == list(ENTSOG_GATE)
            assert row.provenance["grid_cell"]["distance_km"] == approach["distance_km"]
            assert 15 < approach["distance_km"] < 20 and 190 < approach["bearing_deg"] < 215
    result = sea.forecast_days(session, GATE, as_of=NOW, horizon_days=2)
    today = result["days"][0]
    assert today["wave_state"] == "assessed" and today["wave_max_m"] == pytest.approx(1.1)
    assert today["approach"]["cell"] == {"latitude": 51.75, "longitude": 3.75}
    assert today["approach"]["basis"].startswith("nearest sea cell to ")
    assert today["grid_cell"]["latitude"] == 51.75


def test_a_cell_with_a_value_is_the_cell_and_is_recorded_as_such(session) -> None:
    client = SeaClient(lambda _lat, _lon: False)
    report = _capture(session, client)
    assert report["approach"] == {GATE: "nearest"}
    row = next(r for r in _rows(session, "swh") if ":gate-terminal:" in r.series_id)
    approach = row.provenance["approach"]
    assert (approach["ring"], approach["state"]) == (0, "nearest")
    winds = next(points for parameter, points in client.requests if parameter == "10u")
    assert winds[GATE] == ENTSOG_GATE  # no relocation: the nearest cell already is the sea cell


def test_beyond_the_radius_the_wave_is_missing_with_the_reason_and_never_invented(session) -> None:
    client = SeaClient(lambda lat, _lon: lat >= 50.5)  # land for more than 3 cells south
    report = _capture(session, client)
    assert report["approach"] == {GATE: "none_within_radius"}
    assert [r for r in _rows(session, "swh") if ":gate-terminal:" in r.series_id] == []
    wind_row = next(r for r in _rows(session, "10u") if ":gate-terminal:" in r.series_id)
    assert wind_row.provenance["approach"]["state"] == "none_within_radius"
    assert "no sea cell within 3 cells" in wind_row.provenance["approach"]["basis"]
    today = sea.forecast_days(session, GATE, as_of=NOW, horizon_days=1)["days"][0]
    assert today["wave_state"] == "land_cell" and today["wave_max_m"] is None
    assert "within 3 cells" in today["wave_missing_reason"]
    assert today["wind_max_kn"] is not None  # the wind is still read, at the nearest cell


def test_a_reviewed_berth_position_takes_precedence_over_the_map_position(session) -> None:
    entered = datetime(2026, 12, 10, tzinfo=UTC)
    body = {
        "window_kind": "none_stated",
        "document_title": "Invented access code (synthetic)",
        "document_url": "https://example.invalid/code.pdf",
        "review_due_on": date(2027, 6, 1),
        "berth_latitude": 51.6, "berth_longitude": 3.55,
        "position_source_title": "Invented port notice to mariners (synthetic)",
        "position_source_url": "https://example.invalid/notice.pdf",
        "position_source_date": date(2026, 11, 3),
    }
    rule_id = rules.record_rules(session, GATE, body, actor="a", now_utc=entered)["rule_id"]
    # A candidate position is not used: four eyes.
    assert sea.terminal_position(session, GATE, as_of=NOW)["origin"] == "entsog"
    rules.review_rules(session, rule_id, reviewer="b", now_utc=entered)
    position = sea.terminal_position(session, GATE, as_of=NOW)
    assert (position["latitude"], position["longitude"]) == (51.6, 3.55)
    assert position["origin"] == "marine_rules" and position["rule_id"] == rule_id
    assert "Invented port notice" in position["source"] and "2026-11-03" in position["source"]
    # Before the reviewed entry existed, the map position stands.
    assert sea.terminal_position(session, GATE, as_of=datetime(2026, 12, 1, tzinfo=UTC))[
        "origin"] == "entsog"
    # Capture reads there, records it, and the stored position follows.
    client = SeaClient(lambda _lat, _lon: False)
    _capture(session, client)
    waves = next(points for parameter, points in client.requests if parameter == "swh")
    assert waves[GATE] == (51.6, 3.55)
    row = next(r for r in _rows(session, "swh") if ":gate-terminal:" in r.series_id)
    assert row.provenance["approach"]["position"]["origin"] == "marine_rules"
    assert "Invented port notice" in row.provenance["approach"]["position"]["source"]
    assert row.provenance["requested"] == [51.6, 3.55]


def test_the_reader_takes_the_later_stored_row_where_a_moved_cell_left_two_for_one_step(
    session,
) -> None:
    """A cell that moved between captures leaves two rows for one run and step: the later wins."""

    _capture(session, SeaClient(lambda _lat, _lon: False, wind=4.0), steps=(12,))
    later = datetime(2026, 12, 18, 9, 30, tzinfo=UTC)
    _capture(session, SeaClient(_north_is_land, wind=9.0), steps=(12,), now=later)
    assert len([r for r in _rows(session, "10u") if ":gate-terminal:" in r.series_id]) == 2
    day = sea.forecast_days(session, GATE, as_of=later, horizon_days=1)["days"][0]
    assert day["wind_max_kn"] == pytest.approx(9.0 * 2**0.5 * sea.KNOTS_PER_MS, abs=0.1)
    assert day["grid_cell"]["latitude"] == 51.75
