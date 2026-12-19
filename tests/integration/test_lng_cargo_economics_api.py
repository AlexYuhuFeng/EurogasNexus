"""The cargo economics read end to end (CP-12): routes, assumptions, marks, FX, terms.

Figures are synthetic (design C.3 inputs). The hub mark is the firm's own mark and the FX is the
ECB reference rate (spot for a forward month: indicative, "FX: spot").
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eurogas_nexus.api.app import create_app
from eurogas_nexus.core.config import Settings
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import (
    AuditEventRecord,
    FxObservationRecord,
    InterestRateObservationRecord,
    LngTerminalTermsRecord,
    MarketObservationRecord,
)
from eurogas_nexus.db.repositories import identity as identity_repository
from eurogas_nexus.db.repositories.commercial_assumptions import (
    approve_assumption_version,
    create_assumption_set,
    create_assumption_version,
    put_firm_marks,
)
from eurogas_nexus.domain.valuation.assumptions import validate_assumption_value
from eurogas_nexus.domain.valuation.firm_marks import validate_firm_mark
from eurogas_nexus.security import rate_limit as rate_limit_module

PUBLIC_TOKEN = "test-public-api-token"


def _arrival() -> str:
    today = datetime.now(UTC).date()
    year, month = (today.year + 1, 1) if today.month >= 11 else (today.year, today.month + 2)
    return f"{year:04d}-{month:02d}"


@pytest.fixture
def store(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{(tmp_path / 'cargo.sqlite').as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("RUNTIME_STORE_DATABASE_URL", url)
    monkeypatch.setenv("EUROGAS_NEXUS_PUBLIC_API_TOKEN", PUBLIC_TOKEN)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    rate_limit_module._WINDOWS.clear()
    now = datetime.now(UTC)
    bearers = {}
    with Session(engine) as db:
        # c-desk2: the second person on the desk who approves a route (P-17).
        for name, role in (
            ("c-analyst", "ANALYST"),
            ("c-desk2", "ANALYST"),
            ("c-viewer", "VIEWER"),
        ):
            row = identity_repository.create_identity_principal(
                db, name=name, display_name=name, role=role, data_scopes=["*"]
            )
            _key, bearers[name] = identity_repository.create_identity_api_key(db, row.principal_id)
        arrival = _arrival()
        put_firm_marks(
            db,
            [validate_firm_mark("TTF", arrival, "30.00", "EUR/MWh")],
            actor="trader",
            now_utc=now - timedelta(hours=1),
        )
        db.add(
            FxObservationRecord(
                observation_id="ecb-usd",
                pair="EURUSD",
                base_currency="EUR",
                quote_currency="USD",
                rate=1.16,
                rate_type="reference",
                value_date=(now.date() - timedelta(days=1)).isoformat(),
                observed_at_utc=now - timedelta(hours=20),
                source_system="ECB",
                source_reference="ecb",
                freshness="daily",
                research_only=True,
            )
        )
        day = now.date() - timedelta(days=1)
        start = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
        db.add(
            MarketObservationRecord(
                observation_id="eia-hh",
                market_venue="EIA",
                product="HH spot",
                price=3.50,
                unit="USD/MMBtu",
                currency="USD",
                period_start_utc=start,
                period_end_utc=start + timedelta(days=1),
                observed_at_utc=start + timedelta(hours=18),
                source_system="EIA",
                source_reference="eia",
                freshness="end_of_day",
                quality_score=1.0,
                research_only=True,
                metadata_json={"hub": "HH", "tenor": "spot"},
            )
        )
        db.add(
            LngTerminalTermsRecord(
                terminal_id="gate",
                name="Gate",
                country="NL",
                hub="TTF",
                regas_tariff_per_mwh=0.95,
                entry_tariff_per_mwh=0.45,
                fuel_retention_pct=0.5,
                source_note="our terminal agreement",
                updated_by="desk",
                updated_at_utc=now,
            )
        )
        made = create_assumption_set(
            db, name="LNG desk", book_id=None, description="", actor="trader", now_utc=now
        )
        values = [
            validate_assumption_value("lng.cargo_size", 3_800_000),
            validate_assumption_value("lng.charter_hire", 45_000, currency="USD"),
            validate_assumption_value("lng.boil_off", "0.10"),
            validate_assumption_value("lng.port_costs", 150_000, currency="USD"),
            validate_assumption_value("lng.speed", 17),
            validate_assumption_value("lng.ballast_fuel", 2_000),
            validate_assumption_value("lng.insurance", "0.05"),
            validate_assumption_value("lng.fob_slope", "1.15"),
            validate_assumption_value("lng.fob_fee", "2.50", currency="USD"),
        ]
        create_assumption_version(
            db,
            set_id=made["set_id"],
            values=values,
            effective_from=date(2026, 1, 1),
            effective_to=None,
            note="",
            actor="trader",
            now_utc=now - timedelta(hours=2),
        )
        approve_assumption_version(
            db, set_id=made["set_id"], version=1, actor="risk", now_utc=now - timedelta(hours=2)
        )
        db.commit()
    return engine, bearers, arrival


def _h(bearer):
    return {"X-Eurogas-Api-Key": PUBLIC_TOKEN, "X-Eurogas-Identity": bearer}


def _route(client, bearers, route_id: str, route: dict) -> dict:
    """Propose a route (202) and have a second person on the desk approve it (P-17)."""

    proposed = client.put(
        f"/api/lng/freight-routes/{route_id}", json=route, headers=_h(bearers["c-analyst"])
    )
    assert proposed.status_code == 202, proposed.text
    change_id = proposed.json()["data"]["change"]["change_id"]
    approved = client.post(
        f"/api/portfolio/change-requests/{change_id}/approve", headers=_h(bearers["c-desk2"])
    )
    assert approved.status_code == 200, approved.text
    listed = client.get("/api/lng/freight-routes", headers=_h(bearers["c-viewer"])).json()
    return next(row for row in listed["data"] if row["route_id"] == route_id)


def test_fob_and_des_cargoes_in_one_table(store):
    engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    route = {
        "load_port": "Sabine Pass",
        "discharge_port": "Rotterdam",
        "discharge_terminal_id": "gate",
        "routing": "direct",
        "distance_nm": 4900,
        "source": "synthetic test distance",
    }
    assert (
        client.put(
            "/api/lng/freight-routes/sabine-rotterdam", json=route, headers=_h(bearers["c-viewer"])
        ).status_code
        == 403
    )
    saved = _route(client, bearers, "sabine-rotterdam", route)
    assert saved["version"] == 1
    assert saved["provenance"]["second_approval"] is True
    again = _route(client, bearers, "sabine-rotterdam", {**route, "distance_nm": 4950})
    assert again["version"] == 2  # a change adds a version
    listed = client.get("/api/lng/freight-routes", headers=_h(bearers["c-viewer"])).json()["data"]
    assert [(r["route_id"], r["version"], r["distance_nm"]) for r in listed] == [
        ("sabine-rotterdam", 2, 4950.0)
    ]
    _route(client, bearers, "sabine-rotterdam", route)
    body = {
        "arrival_month": arrival,
        "cargoes": [
            {"cargo_id": "us", "label": "US Gulf", "term": "FOB", "route_id": "sabine-rotterdam"},
            {"cargo_id": "des", "label": "DES ARA", "term": "DES", "des_price": 30.00},
            {"cargo_id": "unrouted", "term": "FOB"},
            {"cargo_id": "noroute", "term": "FOB", "route_id": "nowhere"},
        ],
    }
    response = client.post("/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"]))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    us, des, unrouted, noroute = data["cargoes"]
    # HH is the EIA spot as an indicative proxy; the cost side matches design C.3.
    assert us["blocked"] is None and us["cost_usd_mmbtu"] == pytest.approx(7.0408, abs=1e-4)
    assert any("spot proxy" in leg["source"] for leg in us["legs"] if leg["key"] == "hh")
    gate = us["terminals"][0]
    # (30.00 - 0.45) x 0.995 - 0.95 = 28.4523 before carbon; an FOB voyage into an EU terminal
    # also pays EU ETS on half its fuel (the firm's Gate takes the published Gate's country).
    carbon = next(i for i in gate["cost_stack"]["value"] if i["key"] == "carbon_voyage")
    assert carbon["per_mwh"] < 0 and carbon["input_class"] == "assumption"
    assert gate["netback_per_mwh"] == pytest.approx(28.4523 + carbon["per_mwh"], abs=1e-4)
    assert gate["margin_per_mwh"] == pytest.approx(7.7416 + carbon["per_mwh"], abs=1e-3)
    # The firm's own Gate stands for the published one: no second Gate row.
    assert [row["terminal_id"] for row in us["terminals"]].count("gate-terminal") == 0
    assert us["verdict"]["state"] == "positive" and us["verdict"]["best_terminal_id"] == "gate"
    assert gate["regas_basis"] == "firm_terms" and gate["grade"] in {"assumption", "indicative"}
    # DES: 28.4523 - 30.00 = -1.5477 at a 30.00 mark.
    assert des["terminals"][0]["margin_per_mwh"] == pytest.approx(-1.5477, abs=1e-4)
    assert unrouted["blocked"] == "no_distance"  # no route given: never a guessed distance
    assert noroute["blocked"] == "no_distance"
    table = {row["cargo_id"]: row for row in data["table"]}
    assert table["us"]["best_terminal"] == "Gate" and table["des"]["term"] == "DES"
    assert data["fx_method"]
    with Session(engine) as db:
        assert db.query(AuditEventRecord).filter_by(action="lng.freight_route").count() == 3


def test_an_entered_zero_is_a_value_and_a_past_arrival_is_refused(store):
    _engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    _route(
        client,
        bearers,
        "r1",
        {
            "load_port": "A",
            "discharge_port": "B",
            "routing": "direct",
            "distance_nm": 1000,
            "source": "synthetic",
        },
    )
    body = {
        "arrival_month": arrival,
        "cargoes": [{"cargo_id": "x", "term": "FOB", "route_id": "r1", "hire_per_day": 0}],
    }
    ok = client.post("/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"]))
    assert ok.json()["data"]["cargoes"][0]["blocked"] is None  # zero entered is a value
    past = client.post(
        "/api/lng/cargo-economics",
        json={**body, "arrival_month": "2020-01"},
        headers=_h(bearers["c-viewer"]),
    )
    assert past.status_code == 422 and past.json()["detail"]["code"] == "arrival_in_the_past"


def test_a_voyage_the_desk_enters_and_the_delivered_spread(store):
    """No freight route held (the product ships none): the desk states the voyage as a distance
    at a speed, or as days laden; the study then gets the delivered spread by arrival month and
    the margin's sensitivities."""
    _engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    assert (
        client.get("/api/lng/freight-routes", headers=_h(bearers["c-viewer"])).json()["data"] == []
    )
    body = {
        "arrival_month": arrival,
        "series_months": 3,
        "cargoes": [
            {"cargo_id": "nm", "term": "FOB", "distance_nm": 4900, "speed_kn": 17},
            {"cargo_id": "days", "term": "FOB", "laden_days": 12},
        ],
    }
    response = client.post("/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"]))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    nm, days = data["cargoes"]
    assert nm["voyage"]["basis"] == "entered_distance" and days["voyage"]["basis"] == "entered_days"
    assert nm["cost_usd_mmbtu"] == pytest.approx(7.0408, abs=1e-4)
    assert days["cost_usd_mmbtu"] == nm["cost_usd_mmbtu"]  # 12.0 days is 4,900 nm at 17 kn
    distance = next(leg for leg in nm["legs"] if leg["key"] == "distance")
    assert distance["input_class"] == "assumption" and distance["source"].startswith("entered")
    gate = nm["terminals"][0]
    spread = gate["delivered_spread"]
    assert spread["arb_total"] == pytest.approx(spread["netback_total"], abs=0.01)
    assert spread["arb_total"] == pytest.approx(gate["margin_total"], abs=0.01)
    assert {row["key"] for row in nm["sensitivity"]} >= {"hire", "hub", "fx"}
    series = data["delivered_spread_series"]
    assert series["cargo_id"] == "nm" and len(series["points"]) == 3
    assert series["points"][0]["arb_per_mwh"] == pytest.approx(spread["arb_per_mwh"], abs=1e-4)
    bad = client.post(
        "/api/lng/cargo-economics",
        json={**body, "cargoes": [{"cargo_id": "x", "term": "FOB", "laden_days": 0}]},
        headers=_h(bearers["c-viewer"]),
    )
    assert bad.status_code == 422


def _henry_hub_days(db, days: int, price: float = 3.4) -> None:
    today = datetime.now(UTC).date()
    for back in range(2, days + 2):
        day = today - timedelta(days=back)
        start = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
        db.add(
            MarketObservationRecord(
                observation_id=f"eia-rngwhhd-{day.isoformat()}",
                market_venue="EIA",
                product="HH spot",
                price=price + back / 1000,
                unit="USD/MMBtu",
                currency="USD",
                period_start_utc=start,
                period_end_utc=start + timedelta(days=1),
                observed_at_utc=start + timedelta(hours=18),
                source_system="EIA",
                source_reference="eia",
                freshness="end_of_day",
                quality_score=1.0,
                research_only=True,
                metadata_json={"hub": "HH", "tenor": "spot"},
            )
        )


def _ttf_month_ahead_days(db, days: int) -> None:
    now = datetime.now(UTC)
    for back in range(2, days + 2):
        moment = now - timedelta(days=back)
        front = (moment.date().replace(day=1) + timedelta(days=32)).replace(day=1)
        start = datetime.combine(front, datetime.min.time(), tzinfo=UTC)
        db.add(
            MarketObservationRecord(
                observation_id=f"ice-ttf-ma-{back}",
                market_venue="EEX",
                product="TTF month-ahead",
                price=31.0,
                unit="EUR/MWh",
                currency="EUR",
                period_start_utc=start,
                period_end_utc=(start + timedelta(days=32)).replace(day=1),
                observed_at_utc=moment.replace(hour=17),
                source_system="EEX",
                source_reference="ice",
                freshness="end_of_day",
                quality_score=1.0,
                research_only=True,
                metadata_json={"hub": "TTF", "tenor": "month-ahead", "settlement": True},
            )
        )


def test_forward_fx_and_the_henry_hub_history(store):
    """FX for the arrival month: without benchmark fixings no forward can be derived and the
    ECB spot answers, saying so; with €STR and SOFR it is the interest-parity forward, stated per
    month. Henry Hub against TTF, daily: the same chain on each day both prices are held."""
    engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    body = {
        "arrival_month": arrival,
        "history_days": 60,
        "cargoes": [{"cargo_id": "us", "term": "FOB", "distance_nm": 4900}],
    }
    first = client.post("/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"]))
    gate = first.json()["data"]["cargoes"][0]["terminals"][0]
    assert "FX: spot" in gate["fx_source"] and gate["fx_usd_per_unit"] == 1.16
    with Session(engine) as db:
        today = datetime.now(UTC).date()
        for benchmark, currency, rate in (("ESTR", "EUR", 2.0), ("SOFR", "USD", 4.0)):
            db.add(
                InterestRateObservationRecord(
                    observation_id=f"{benchmark}-{today}",
                    benchmark_id=benchmark,
                    currency=currency,
                    value_date=today - timedelta(days=1),
                    rate_pct=rate,
                    day_count="ACT/360",
                    source_system="ECB" if currency == "EUR" else "NYFED",
                    source_reference="test",
                    ingested_at_utc=datetime.now(UTC),
                )
            )
        _henry_hub_days(db, 30)
        _ttf_month_ahead_days(db, 30)
        # The TTF closes are EEX's: read with a key that holds that entitlement.
        reader = identity_repository.create_identity_principal(
            db, name="eex-reader", display_name="eex", role="VIEWER", data_scopes=["EEX"]
        )
        _key, eex = identity_repository.create_identity_api_key(
            db, reader.principal_id, scopes=["EEX"]
        )
        db.commit()
    data = client.post("/api/lng/cargo-economics", json=body, headers=_h(eex)).json()["data"]
    us = data["cargoes"][0]
    gate = us["terminals"][0]
    # USD rates above EUR rates: the EUR/USD forward is above spot, derived, for the month.
    assert gate["fx_usd_per_unit"] > 1.16
    assert "derived" in gate["fx_source"] and "value date" in gate["fx_source"]
    hh = next(leg for leg in us["legs"] if leg["key"] == "hh")
    assert hh["input_class"] == "indicative" and "(EIA), spot proxy" in hh["source"]
    history = data["delivered_spread_history"]
    assert history["hub"] == "TTF" and history["hh_source"] == "EIA"
    assert len(history["points"]) == 30
    point = history["points"][-1]
    assert point["hub_per_mwh"] == 31.0 and point["simulated"] is False
    assert point["arb_per_mwh"] == pytest.approx(31.0 - point["delivered_per_mwh"], abs=1e-3)


def test_the_standard_cargo_opens_priced_and_labels_what_is_not_held(store):
    """Research → Cargo & netback opens on the desk's standard cargo: what the request and the
    assumption set do not hold is the desk standard, each figure labelled; the set's own
    figures still win."""
    _engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    body = {
        "arrival_month": arrival,
        "cargoes": [{"cargo_id": "s", "term": "FOB", "standard": True}],
    }
    data = client.post(
        "/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"])
    ).json()["data"]
    cargo = data["cargoes"][0]
    assert cargo["blocked"] is None and cargo["voyage"]["basis"] == "standard"
    distance = next(leg for leg in cargo["legs"] if leg["key"] == "distance")
    assert distance["source"].startswith("desk standard") and distance["amount"] == 4900
    hire = next(leg for leg in cargo["legs"] if leg["key"] == "hire")
    assert not hire["source"].startswith("desk standard")  # the approved set holds it
    without = client.post(
        "/api/lng/cargo-economics",
        json={**body, "cargoes": [{"cargo_id": "s", "term": "FOB"}]},
        headers=_h(bearers["c-viewer"]),
    ).json()["data"]["cargoes"][0]
    assert without["blocked"] == "no_distance"  # never a guessed voyage unless asked


def test_cargo_economics_api_applies_hedging_financing_costs_and_des_benchmark_normalization(store):
    _engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    base_body = {
        "arrival_month": arrival,
        "cargoes": [
            {
                "cargo_id": "fob-base",
                "term": "FOB",
                "distance_nm": 4900,
                "speed_kn": 17,
            },
            {
                "cargo_id": "fob-hedged",
                "term": "FOB",
                "distance_nm": 4900,
                "speed_kn": 17,
                "exchange_clearing_fee_per_mwh": 0.05,
                "hedge_slippage_per_mwh": 0.15,
                "financing_rate_pct": 6.0,
                "working_capital_days": 30,
            },
            {
                "cargo_id": "des-ttf-da",
                "term": "DES",
                "des_pricing_mode": "index",
                "des_benchmark": "TTF day-ahead",
                "des_premium": -0.5,
                "des_price_unit": "per_mwh",
                "des_currency": "EUR",
            },
        ],
    }
    response = client.post(
        "/api/lng/cargo-economics", json=base_body, headers=_h(bearers["c-viewer"])
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    fob_base, fob_hedged, des_ttf = payload["data"]["cargoes"]

    base_gate = fob_base["terminals"][0]
    hedged_gate = fob_hedged["terminals"][0]
    assert hedged_gate["netback_per_mwh"] < base_gate["netback_per_mwh"]
    assert hedged_gate["margin_per_mwh"] < base_gate["margin_per_mwh"]
    assert hedged_gate["margin_total"] < base_gate["margin_total"]
    value_keys = {item["key"] for item in hedged_gate["cost_stack"]["value"]}
    assert {"exchange_clearing", "hedge_slippage", "financing_carry"} <= value_keys
    step_keys = {step["key"] for step in hedged_gate["steps"]}
    assert {"exchange_clearing", "hedge_slippage", "financing_carry"} <= step_keys

    # des_benchmark "TTF day-ahead" normalized to "TTF" and priced against the 30.00 TTF mark.
    assert des_ttf["blocked"] is None
    assert des_ttf["units"]["des"]["benchmark"] == "TTF"
    assert des_ttf["units"]["des"]["per_mwh"] == pytest.approx(29.50, abs=1e-4)

    # Manual inputs recorded for the entered execution cost fields.
    manual_names = {item["name"] for item in payload["meta"]["manual_inputs"]}
    assert "cargoes[fob-hedged].exchange_clearing_fee_per_mwh" in manual_names
    assert "cargoes[fob-hedged].hedge_slippage_per_mwh" in manual_names
    assert "cargoes[fob-hedged].financing_rate_pct" in manual_names
    assert "cargoes[fob-hedged].working_capital_days" in manual_names


def test_tso_entry_tariff_sql_filtering_and_series_cache(store):
    """SQL filtering in _tso_entry_tariff matches both point_id and token-based ENTSOG rows,
    returns None without scanning when no identifier/token is usable, and tso_cache prevents
    repeat tso_tariffs queries across series_months."""

    from sqlalchemy import event

    from eurogas_nexus.application import lng_cargo_economics as app_cargo
    from eurogas_nexus.db.models import TsoTariffRecord

    engine, bearers, arrival = store
    now = datetime.now(UTC)
    start_year = int(arrival[:4])
    eff_from = datetime(start_year - 1, 10, 1, tzinfo=UTC)
    eff_to = datetime(start_year + 3, 9, 30, tzinfo=UTC)

    def _tariff_row(
        tariff_id: str,
        *,
        country: str,
        tso: str,
        point_id: str,
        point_name: str,
        value: float,
        currency: str = "EUR",
        unit: str = "EUR/MWh",
        product: str = "MONTHLY",
        status: str = "FINAL",
    ) -> TsoTariffRecord:
        return TsoTariffRecord(
            tariff_id=tariff_id,
            document_id="entsog-perf-doc",
            country=country,
            tso=tso,
            market_area="THE",
            gas_year=f"{start_year}/{str(start_year + 1)[-2:]}",
            point_id=point_id,
            source_point_name=point_name,
            direction="ENTRY",
            capacity_product=product,
            firmness="FIRM",
            tariff_value=value,
            currency=currency,
            unit=unit,
            effective_from=eff_from,
            effective_to=eff_to,
            tariff_status=status,
            source_table="ENTSOG TP tariffsfulls",
            source_page=None,
            source_refs=[],
            manual_review_required=status != "FINAL",
            created_at_utc=now,
        )

    with Session(engine) as db:
        # Mark THE forward price for Wilhelmshaven / Brunsbüttel / Lubmin terminals.
        put_firm_marks(
            db,
            [validate_firm_mark("THE", arrival, "32.00", "EUR/MWh")],
            actor="trader",
            now_utc=now - timedelta(hours=1),
        )
        # Seed:
        # 1. point_id-matched row for wilhelmshaven:fsru-1 (LNG-00083)
        # 2. token-matched row for lubmin/mukran-like point without matching point_id
        # 3. unrelated European rows that SQL filtering must exclude
        db.add_all(
            [
                _tariff_row(
                    "entsog-whv-point",
                    country="DE",
                    tso="Open Grid Europe",
                    point_id="LNG-00083",
                    point_name="Unrelated Label",
                    value=0.42,
                ),
                _tariff_row(
                    "entsog-lubmin-token",
                    country="DE",
                    tso="GASCADE",
                    point_id="LNG-OTHER-999",
                    point_name="Lubmin LNG Entry",
                    value=0.31,
                ),
                _tariff_row(
                    "entsog-unrelated-es",
                    country="ES",
                    tso="Enagas",
                    point_id="LNG-ES-001",
                    point_name="Barcelona LNG",
                    value=1.25,
                ),
                _tariff_row(
                    "entsog-wrong-country-lubmin",
                    country="FR",
                    tso="GRTgaz",
                    point_id="LNG-FR-999",
                    point_name="Lubmin Mirror",
                    value=9.99,
                ),
            ]
        )
        db.commit()

        # Verify direct SQL filtering for point_id, token-based match, and short-circuiting.
        terms = {t.terminal_id: t for t in app_cargo._terminals(db, [], study=True)}
        whv = terms["wilhelmshaven:fsru-1"]
        res_whv = app_cargo._tso_entry_tariff(db, whv, date(start_year, 1, 1), "EUR", "spot")
        assert res_whv is not None
        assert float(res_whv[0].value) == pytest.approx(0.42)
        assert res_whv[1]["charge_id"] == "entsog-whv-point"

        token_only_term = app_cargo._Terminal(
            terminal_id="lubmin-custom",
            name="Lubmin",
            hub="THE",
            gas_in_kind_pct=None,
            entry_per_mwh=None,
            excludes=(),
            published=None,
        )
        res_tok = app_cargo._tso_entry_tariff(
            db, token_only_term, date(start_year, 1, 1), "EUR", "spot"
        )
        assert res_tok is not None
        assert float(res_tok[0].value) == pytest.approx(0.31)
        assert res_tok[1]["charge_id"] == "entsog-lubmin-token"

        short_term = app_cargo._Terminal(
            terminal_id="short-id",
            name="ab",
            hub="TTF",
            gas_in_kind_pct=None,
            entry_per_mwh=None,
            excludes=(),
            published=None,
        )
        tso_sql: list[str] = []

        def _capture_sql(_conn, _cursor, statement, _parameters, _context, _executemany):
            if "tso_tariffs" in statement:
                tso_sql.append(statement)

        event.listen(engine, "before_cursor_execute", _capture_sql)
        try:
            assert (
                app_cargo._tso_entry_tariff(db, short_term, date(start_year, 1, 1), "EUR", "spot")
                is None
            )
            assert tso_sql == []
        finally:
            event.remove(engine, "before_cursor_execute", _capture_sql)

    client = TestClient(create_app(Settings(api_profile="release")))
    body = {
        "arrival_month": arrival,
        "series_months": 12,
        "series_terminal_id": "wilhelmshaven:fsru-1",
        "terminal_ids": ["wilhelmshaven:fsru-1"],
        "cargoes": [
            {"cargo_id": "us", "term": "FOB", "distance_nm": 4900, "speed_kn": 17},
            {"cargo_id": "us-2", "term": "FOB", "distance_nm": 5100, "speed_kn": 17},
        ],
    }

    from sqlalchemy.engine import Engine

    tso_queries: list[str] = []

    def _count_tso_queries(_conn, _cursor, statement, _parameters, _context, _executemany):
        if "tso_tariffs" in statement:
            tso_queries.append(statement)

    event.listen(Engine, "before_cursor_execute", _count_tso_queries)
    try:
        response = client.post(
            "/api/lng/cargo-economics", json=body, headers=_h(bearers["c-viewer"])
        )
    finally:
        event.remove(Engine, "before_cursor_execute", _count_tso_queries)

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert len(data["delivered_spread_series"]["points"]) == 12
    # 2 cargoes + 12 series_months = 14 evaluations of wilhelmshaven:fsru-1,
    # but tso_cache ensures only 1 SQL query hits tso_tariffs for ("wilhelmshaven:fsru-1", "EUR").
    assert len(tso_queries) == 1
    whv_row = data["cargoes"][0]["terminals"][0]
    assert whv_row["versions"]["entry"][0]["charge_id"] == "entsog-whv-point"



def test_the_firms_own_december_mark_is_the_default_carbon_price_and_is_named(store):
    """The ETRM's mark for the arrival year's December EUA is preferred to the licensed forward
    and the desk standard; an entered price still wins; without a mark nothing changes."""

    from decimal import Decimal

    from eurogas_nexus.db.models import CarbonMarkRecord

    engine, bearers, arrival = store
    client = TestClient(create_app(Settings(api_profile="release")))
    route = {
        "load_port": "Sabine Pass", "discharge_port": "Rotterdam",
        "discharge_terminal_id": "gate", "routing": "direct", "distance_nm": 4900,
        "source": "synthetic test distance",
    }  # fmt: skip
    _route(client, bearers, "sabine-rotterdam", route)
    body = {
        "arrival_month": arrival,
        "cargoes": [{"cargo_id": "us", "term": "FOB", "route_id": "sabine-rotterdam"}],
    }

    def carbon(extra: dict | None = None):
        response = client.post(
            "/api/lng/cargo-economics", json={**body, **(extra or {})},
            headers=_h(bearers["c-viewer"]),
        )
        assert response.status_code == 200, response.text
        cargo = response.json()["data"]["cargoes"][0]
        gate = cargo["terminals"][0]
        item = next(i for i in gate["cost_stack"]["value"] if i["key"] == "carbon_voyage")
        return item, cargo

    standard, _ = carbon()
    assert "70 EUR/t" in standard["source"] and standard["input_class"] == "assumption"
    year = int(arrival[:4])
    today = datetime.now(UTC).date()
    with Session(engine) as db:
        db.add(
            CarbonMarkRecord(
                mark_key=f"ETRM:EUA:Dec-{year % 100:02d}:{today.isoformat()}", system="ETRM",
                allowance="EUA", contract=f"Dec-{year % 100:02d}", mark_date=today,
                price=Decimal("84.00"), price_unit="EUR/t", source="Invented curve",
                content_digest="x", file_name="t.csv", first_read_at_utc=datetime.now(UTC),
                changed_at_utc=datetime.now(UTC),
            )
        )
        db.add(  # another year's mark is not this cargo's
            CarbonMarkRecord(
                mark_key=f"ETRM:EUA:Dec-{(year + 5) % 100:02d}:{today.isoformat()}",
                system="ETRM", allowance="EUA", contract=f"Dec-{(year + 5) % 100:02d}",
                mark_date=today, price=Decimal("999"), price_unit="EUR/t", source="x",
                content_digest="y", file_name="t.csv", first_read_at_utc=datetime.now(UTC),
                changed_at_utc=datetime.now(UTC),
            )
        )
        db.commit()
    marked, cargo = carbon()
    assert f"firm's mark, {today.isoformat()}" in marked["source"]
    assert "84" in marked["source"] and "Invented curve" in marked["source"]
    assert marked["input_class"] == "assumption"  # the voyage item is a desk assumption
    assert marked["per_mwh"] == pytest.approx(standard["per_mwh"] * 84 / 70, abs=2e-4)
    assert cargo["eua"]["input_class"] == "firm_mark"
    assert cargo["eua"]["source"].startswith("firm's mark, ")
    entered, cargo = carbon({"eua_eur_t": 50})
    assert "entered: EUA" in entered["source"] and cargo["eua"]["eur_t"] == 50.0
    assert entered["per_mwh"] == pytest.approx(standard["per_mwh"] * 50 / 70, abs=2e-4)
