"""The regas contract through the API: a case from each kind of contract, a first-version case
carried over, a published figure not held, the send-out profile checked, the owner statement,
the optimiser input and book isolation.

Every figure is invented for the test; no publisher's document is used.
"""

from __future__ import annotations

import copy
import io
from decimal import Decimal

import pypdf
import pytest
from fastapi.testclient import TestClient

from eurogas_nexus.api.app import create_app
from tests.api.test_regas_auction_api import _body, _open, _setup


@pytest.fixture
def desk(tmp_path, monkeypatch):
    engine, who = _setup(tmp_path, monkeypatch)
    return engine, who, TestClient(create_app())


def _choices(client, headers):
    listing = client.get("/api/desk/regas-auctions", headers=headers)
    assert listing.status_code == 200, listing.text
    return listing.json()["data"]["choices"]


def _template(client, headers, key):
    found = next(t for t in _choices(client, headers)["contract_templates"] if t["key"] == key)
    return copy.deepcopy(found["terms"])


def _element(terms, key):
    return next(e for e in terms["element"] if e["key"] == key)


def _agency_fee_body(client, headers):
    terms = _template(client, headers, "agency_fixed_fee")
    terms["remuneration"]["fixed"][0]["amount"] = "0.10"
    terms["bid_limit"]["minimum"] = "28.50"
    _element(terms, "demurrage")["value"] = "40000"
    return _body(
        title="Agency slot",
        contract={"template": "agency_fixed_fee", **terms},
        offer={"kind": "none"},
        costs={"regas_fee": {"value": "450000"}, "gas_in_kind": {"value": "1"},
               "entry": {"value": "0.50"}, "port_dues": {"value": "120000"},
               "balancing": {"value": "0.02"}},
    )


def _answer(client, headers, case_id):
    read = client.get(f"/api/desk/regas-auctions/{case_id}", headers=headers)
    assert read.status_code == 200, read.text
    return read.json()["data"]["answer"]


def test_the_templates_are_offered_with_their_terms(desk):
    _engine, who, client = desk
    keys = {t["key"] for t in _choices(client, who["trader.a"])["contract_templates"]}
    assert {"principal_des", "agency_fixed_fee", "agency_profit_share"} <= keys


def test_an_agency_case_shows_both_accounts_and_the_owner_limit(desk):
    _engine, who, client = desk
    body = _agency_fee_body(client, who["trader.a"])
    body.pop("book_id")
    case = _open(client, who["trader.a"], **body)
    stored = case["inputs"]["contract"]
    assert stored["template"]["key"] == "agency_fixed_fee"
    assert stored["remuneration"]["fixed"][0]["amount"]["by"] == "trader.a"
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["computed"] is True, answer.get("missing")
    assert answer["contract"]["role"] == "agency"
    assert answer["contract"]["carried_over"] is False
    parties = {row["at"]: row for row in answer["parties"]}
    assert set(parties) >= {"max_bid", "level"}
    # The owner nets exactly the minimum at the slot price limit under the contract.
    at_max = parties["max_bid"]
    assert Decimal(at_max["owner"]["per_mwh"]).quantize(Decimal("0.0001")) == Decimal("28.5000")
    # The desk keeps its fee and carries the balancing charges, whatever the slot costs.
    fee = Decimal("0.10") * Decimal(990_000)
    balancing = Decimal("0.02") * Decimal(990_000)
    for row in answer["parties"]:
        assert Decimal(row["desk"]["total"]) == (fee - balancing).quantize(Decimal("0.01"))
    assert answer["fx"] is None or answer["fx"]["auto_hedge"] is False


def test_a_published_figure_not_held_says_who_publishes_it(desk):
    _engine, who, client = desk
    body = _agency_fee_body(client, who["trader.a"])
    body["costs"].pop("port_dues")
    body.pop("book_id")
    case = _open(client, who["trader.a"], **body)
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["computed"] is False
    assert "cost:port_dues" in answer["missing"]
    line = next(item for item in answer["cost_lines"] if item["key"] == "port_dues")
    assert "not held: published by the port authority" in line["source"]


def test_a_silent_bid_limit_asks_the_trader(desk):
    _engine, who, client = desk
    body = _agency_fee_body(client, who["trader.a"])
    body["contract"]["bid_limit"]["measured_against"] = ""
    body.pop("book_id")
    case = _open(client, who["trader.a"], **body)
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["state"] == "bid_limit_undefined"
    assert answer["question"]["key"] == "bid_limit_measured_against"
    assert [o["value"] for o in answer["question"]["options"]] == ["desk", "owner"]
    assert answer.get("max_bid_total") is None


def test_a_first_version_case_is_carried_over_unchanged(desk):
    _engine, who, client = desk
    case = _open(client, who["trader.a"])
    assert "contract" not in case["inputs"] or case["inputs"]["contract"] is None
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["contract"]["carried_over"] is True
    assert answer["contract"]["template"]["key"] == "first_version"
    assert answer["state"] == "room"


def test_the_send_out_profile_is_checked_against_the_slot_and_the_terminal(desk):
    _engine, who, client = desk
    good = {"mwh": ["250000", "250000", "250000", "250000"],
            "limits": {"min_mwh_d": "100000", "max_mwh_d": "300000"}}
    case = _open(client, who["trader.a"], profile=good)
    assert case["inputs"]["profile"]["mwh"] == good["mwh"]
    for bad, word in (
        ({"mwh": ["250000", "250000", "250000", "200000"]}, "slot"),
        ({"mwh": ["400000", "200000", "200000", "200000"],
          "limits": {"max_mwh_d": "300000"}}, "maximum"),
        ({"mwh": ["50000", "350000", "300000", "300000"],
          "limits": {"min_mwh_d": "100000"}}, "minimum"),
    ):
        refused = client.post("/api/desk/regas-auctions", json=_body(profile=bad),
                              headers=who["trader.a"])
        assert refused.status_code == 422, refused.text
        assert word in refused.text


def test_the_owner_statement_and_the_optimiser_input(desk):
    _engine, who, client = desk
    body = _agency_fee_body(client, who["trader.a"])
    body.pop("book_id")
    agency = _open(client, who["trader.a"], **body)
    principal = _open(client, who["trader.a"])

    pdf = client.get(f"/api/desk/regas-auctions/{agency['case_id']}/owner-statement",
                     params={"language": "en", "format": "pdf"}, headers=who["trader.a"])
    assert pdf.status_code == 200, pdf.text
    text = "".join(page.extract_text() for page in pypdf.PdfReader(io.BytesIO(pdf.content)).pages)
    assert "Cargo Owner One" in text
    refused = client.get(f"/api/desk/regas-auctions/{principal['case_id']}/owner-statement",
                         params={"language": "en", "format": "pdf"}, headers=who["trader.a"])
    assert refused.status_code == 409

    plan = client.get(f"/api/desk/regas-auctions/{principal['case_id']}/optimiser-input",
                      headers=who["trader.a"])
    assert plan.status_code == 200, plan.text
    data = plan.json()["data"]
    assert data["usable"] is True, data
    # The won or planned slot is a terminal the fleet optimiser can plan a cargo into.
    run = client.post("/api/lng/milp/optimize", json=data["body"], headers=who["trader.a"])
    assert run.status_code == 200, run.text
    result = run.json()["data"]
    assert result["status"] in ("optimal", "Optimal"), result
    assigned = result["assignments"][0]
    assert assigned["terminal_id"] == data["body"]["terminals"][0]["terminal_id"]
    # One model: the optimiser's margin on the cargo is the case's room before the slot, which
    # is the price at target margin when the desk carries everything (the first-version contract).
    case_answer = _answer(client, who["trader.a"], principal["case_id"])
    assert abs(Decimal(str(assigned["net_margin_eur"])) - Decimal(case_answer["max_bid_total"])) \
        < Decimal(1)


def test_book_isolation_for_the_contract_reads(desk):
    _engine, who, client = desk
    case = _open(client, who["trader.a"])
    for path in ("owner-statement", "optimiser-input"):
        hidden = client.get(f"/api/desk/regas-auctions/{case['case_id']}/{path}",
                            params={"language": "en", "format": "pdf"} if path.startswith("owner")
                            else None, headers=who["trader.b"])
        assert hidden.status_code == 404, (path, hidden.text)


_HH_FORMULA = {"kind": "formula", "index_hub": "HH", "pricing": "month",
               "pricing_month": "2027-01", "slope": "1.2", "constant": "4.50",
               "constant_unit": "MMBtu", "tolerance_pct": "5"}


def test_a_henry_hub_price_typed_by_hand_is_read_in_usd_per_mmbtu(desk):
    """1.2 x HH + 4.50 USD/MMBtu, HH typed as 3.00, 0.92 EUR/USD: 25.4273 EUR/MWh.

    (1.2 x 3.00 + 4.50) = 8.10 USD/MMBtu x 3.412141633 MMBtu/MWh = 27.6383 USD/MWh x 0.92.
    The typed 3.00 used to be read as 3.00 USD/MWh (17.4383 EUR/MWh).
    """

    _engine, who, client = desk
    case = _open(client, who["trader.a"], offer=_HH_FORMULA,
                 prices={"TTF": {"all": "30.60"}, "HH": {"all": "3.00"}}, fx="0.92")
    assert case["inputs"]["prices"]["HH"]["unit"] == "USD/MMBtu"
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["cargo_price_per_mwh"] == "25.4273"
    terms = answer["price_terms"]
    assert terms["index"] == "10.2364" and terms["index_unit"] == "USD/MWh"
    assert terms["per_mwh"] == "27.6383" and terms["in_hub_currency"] == "25.4273"
    assert answer["price_units"] == {"TTF": "EUR/MWh", "HH": "USD/MMBtu"}
    read = next(r for r in answer["reads"] if r["key"] == "price:HH:2027-01")
    assert (read["native_value"], read["native_unit"]) == ("3.00", "USD/MMBtu")
    assert read["source"].startswith("entered by hand")
    assert "price:HH:2027-01" in answer["hand_entered"]


def test_a_hand_price_in_a_unit_not_known_or_ambiguous_is_refused(desk):
    _engine, who, client = desk
    for hub, unit_text in (("HH", "USD/GJ"), ("HH", "EUR/MWh"), ("NBP", "EUR/MWh"),
                           ("TTF", "EUR/bbl")):
        refused = client.post("/api/desk/regas-auctions", json=_body(
            offer=_HH_FORMULA, fx="0.92",
            prices={"TTF": {"all": "30.60"}, hub: {"all": "3.00", "unit": unit_text}}),
            headers=who["trader.a"])
        assert refused.status_code == 422, (hub, unit_text, refused.text)
        assert "price_unit_invalid" in refused.text, refused.text
    # The hub's own quotation, or per MWh in its currency, stated explicitly, is accepted.
    case = _open(client, who["trader.a"], offer=_HH_FORMULA, fx="0.92",
                 prices={"TTF": {"all": "30.60"}, "HH": {"all": "10.2364", "unit": "usd/mwh"}})
    assert case["inputs"]["prices"]["HH"]["unit"] == "USD/MWh"


def test_an_nbp_price_typed_in_pounds_per_therm_is_a_hundred_times_pence(desk):
    """NBP typed as 0.70 GBP/th (pounds) and as 70 GBp/th (pence) are one price:
    0.70 x 34.1214163 th/MWh = 23.8850 GBP/MWh. GBP/th used to be refused, because the unit
    authority read it as pence (0.70 p/th = 0.2388 GBP/MWh)."""

    _engine, who, client = desk
    offer = {**_HH_FORMULA, "index_hub": "NBP", "slope": "1", "constant": "0",
             "constant_unit": "MWh"}
    indices = {}
    for typed, unit_text in (("0.70", "GBP/th"), ("70", "GBp/th"), ("0.70", "GBP/therm")):
        case = _open(client, who["trader.a"], offer=offer, fx="1.15",
                     prices={"TTF": {"all": "30.60"}, "NBP": {"all": typed, "unit": unit_text}})
        stored = case["inputs"]["prices"]["NBP"]["unit"]
        terms = _answer(client, who["trader.a"], case["case_id"])["price_terms"]
        indices[unit_text] = (stored, terms["index"], terms["index_unit"])
    assert indices == {"GBP/th": ("GBP/th", "23.8850", "GBP/MWh"),
                       "GBp/th": ("GBp/th", "23.8850", "GBP/MWh"),
                       "GBP/therm": ("GBP/th", "23.8850", "GBP/MWh")}


def test_a_hand_price_saved_before_units_were_stated_stays_per_mwh():
    from eurogas_nexus.application.regas_auction import hand_price_unit

    legacy = {"all": {"value": "30.60", "by": "trader.a", "at": "2026-11-28T09:00:00Z"}}
    assert hand_price_unit("NBP", None, legacy) == "GBP/MWh"
    assert hand_price_unit("NBP", None, None) == "GBp/th"
    assert hand_price_unit("NBP", None, {**legacy, "unit": "GBp/th"}) == "GBp/th"


def test_an_agency_case_is_not_fleet_optimiser_input(desk):
    """The desk does not buy the owner's cargo: the optimiser would value the owner's gas as the
    desk's, free (it used to be usable with a cargo cost of 0.0)."""

    _engine, who, client = desk
    body = _agency_fee_body(client, who["trader.a"])
    body.pop("book_id")
    agency = _open(client, who["trader.a"], **body)
    plan = client.get(f"/api/desk/regas-auctions/{agency['case_id']}/optimiser-input",
                      headers=who["trader.a"])
    assert plan.status_code == 200, plan.text
    data = plan.json()["data"]
    assert data["usable"] is False and data["reason"] == "desk_does_not_buy", data
    assert data["body"] is None


def test_a_template_named_with_some_sections_keeps_the_rest_of_the_template(desk):
    """{"template": "agency_fixed_fee", "bid_limit": {...}} used to replace the whole template:
    the case became "the desk buys, keeps 100 % of the revenue and pays the slot" while still
    labelled agency."""

    _engine, who, client = desk
    case = _open(client, who["trader.a"], offer={"kind": "none"},
                 costs={"regas_fee": {"value": "450000"}}, contract={
        "template": "agency_fixed_fee",
        "bid_limit": {"measured_against": "owner", "minimum": "28.50",
                      "basis": "per_mwh_unloaded"}})
    stored = case["inputs"]["contract"]
    template = _template(client, who["trader.a"], "agency_fixed_fee")
    assert stored["role"] == "agency" and stored["cargo"]["purchase"] is False
    assert stored["revenue"] == template["revenue"] and stored["slot"] == template["slot"]
    assert [e["key"] for e in stored["element"]] == [e["key"] for e in template["element"]]
    assert stored["remuneration"]["paid_by"] == template["remuneration"]["paid_by"]
    assert stored["bid_limit"]["minimum"]["value"] == "28.50"


def test_a_contract_with_no_costs_is_refused(desk):
    _engine, who, client = desk
    refused = client.post("/api/desk/regas-auctions", headers=who["trader.a"], json=_body(
        contract={"role": "agency", "cargo": {"purchase": False},
                  "bid_limit": {"measured_against": "owner", "minimum": "1"}}))
    assert refused.status_code == 422, refused.text
    assert "at least one element" in refused.text


def test_contract_figures_out_of_bounds_are_refused_not_a_server_error(desk):
    _engine, who, client = desk
    headers = who["trader.a"]
    share = _template(client, headers, "agency_profit_share")
    share["remuneration"]["share"].update(pct="1E-30", above_per_mwh="28.50")
    share["remuneration"]["floor"] = "50000"
    share["bid_limit"]["minimum"] = "29.00"
    capped = _template(client, headers, "agency_profit_share")
    capped["remuneration"].update(floor="50000", cap="10000")
    for terms, key, word in ((share, "agency_profit_share", "profit share"),
                             (capped, "agency_profit_share", "below the floor")):
        refused = client.post("/api/desk/regas-auctions", headers=headers, json=_body(
            contract={"template": key, **terms}, offer={"kind": "none"}))
        assert refused.status_code == 422, refused.text
        assert word in refused.text
    # Gas kept in kind adding up to 100 %: nothing would be sent out.
    terms = _template(client, headers, "principal_des")
    terms["element"].append({"key": "boil_off", "label": "Boil-off", "measure": "percent_in_kind",
                             "source": "hand", "bearer": "desk"})
    refused = client.post("/api/desk/regas-auctions", headers=headers, json=_body(
        contract={"template": "principal_des", **terms},
        costs={"gas_in_kind": {"value": "60"}, "boil_off": {"value": "40"}}))
    assert refused.status_code == 422, refused.text
    assert "under 100 %" in refused.text


def test_a_late_ship_moving_send_out_past_the_slot_is_said(desk):
    _engine, who, client = desk
    late = _open(client, who["trader.a"], delay_days=2)
    answer = _answer(client, who["trader.a"], late["case_id"])
    assert "2 send-out days past the slot's last day (2027-01-13)" in answer["window_note"]
    timing = answer["timing"]
    assert timing["window"] == {"first_day": "2027-01-10", "last_day": "2027-01-13"}
    assert timing["late_leaves_window"] is True
    rows = {row["offset"]: row for row in timing["rows"]}
    assert rows[2]["outside_window_days"] == 2 and rows[-2]["outside_window_days"] == 2
    planned = _answer(client, who["trader.a"], _open(client, who["trader.a"])["case_id"])
    assert planned["window_note"] is None
    assert {r["offset"]: r["outside_window_days"] for r in planned["timing"]["rows"]}[0] == 0


def test_a_partial_bid_limit_keeps_what_the_template_measures_it_against(desk):
    """{"template": ..., "bid_limit": {"minimum": ...}} used to drop the template's
    ``measured_against`` and ``basis``: the case then asked whose minimum it was although the
    template says so. The section merges one level deeper; a field given still wins."""

    _engine, who, client = desk
    template = _template(client, who["trader.a"], "agency_fixed_fee")
    assert template["bid_limit"]["measured_against"]
    case = _open(client, who["trader.a"], offer={"kind": "none"},
                 costs={"regas_fee": {"value": "450000"}}, contract={
        "template": "agency_fixed_fee", "bid_limit": {"minimum": "28.50"}})
    stored = case["inputs"]["contract"]["bid_limit"]
    assert stored["measured_against"] == template["bid_limit"]["measured_against"]
    assert stored["basis"] == template["bid_limit"]["basis"]
    assert stored["minimum"]["value"] == "28.50"
    answer = _answer(client, who["trader.a"], case["case_id"])
    assert answer["state"] != "bid_limit_undefined"
    assert answer["contract"]["bid_limit"]["measured_against"] == (
        template["bid_limit"]["measured_against"])
    silent = _open(client, who["trader.a"], offer={"kind": "none"},
                   costs={"regas_fee": {"value": "450000"}}, contract={
        "template": "agency_fixed_fee",
        "bid_limit": {"minimum": "28.50", "measured_against": ""}})
    assert silent["inputs"]["contract"]["bid_limit"]["measured_against"] == ""
