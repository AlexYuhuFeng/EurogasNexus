"""The carbon desk's position arithmetic (EUA, UKA): net tonnes, options by notional."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from eurogas_nexus.domain import carbon
from eurogas_nexus.domain.carbon import CarbonLeg

TODAY = date(2026, 12, 19)


def _leg(trade_id, side, tonnes, *, instrument="future", allowance="EUA", year=2026,
         delivery=date(2026, 12, 14), book="A", **terms) -> CarbonLeg:
    return CarbonLeg(trade_id, book, allowance, instrument, side, Decimal(tonnes), year,
                     delivery, **terms)  # fmt: skip


def test_contract_names_read_alike_and_say_december() -> None:
    assert carbon.parse_contract("spot") == ("spot", None)
    for text in ("Dec-26", "DEC26", "dec 2026", "December-2026"):
        assert carbon.parse_contract(text) == ("Dec-26", 2026)
    for text in ("Mar-27", "Dec-1999", "", "Dec-"):
        with pytest.raises(ValueError):
            carbon.parse_contract(text)
    assert carbon.december_label(2031) == "Dec-31"
    assert carbon.ALLOWANCES == {"EUA": ("EUR", "EUR/t"), "UKA": ("GBP", "GBP/t")}


def test_spot_and_futures_net_one_for_one_per_book_allowance_and_contract() -> None:
    legs = [
        _leg("1", "BUY", "50000"),
        _leg("2", "SELL", "20000"),
        _leg("3", "BUY", "5000", year=2027, delivery=date(2027, 12, 13)),
        _leg("4", "BUY", "1000", allowance="UKA"),
        _leg("5", "BUY", "7000", book="B"),
        _leg("6", "SELL", "2000", instrument="spot", delivery=date(2026, 12, 18)),
        _leg("7", "BUY", "4000", instrument="auction", delivery=date(2026, 12, 22)),
    ]
    rows = {(r["book_id"], r["allowance"], r["contract"]): r
            for r in carbon.net_positions(legs, TODAY)}  # fmt: skip
    dec26 = rows[("A", "EUA", "Dec-26")]
    assert dec26["net_t"] == Decimal("30000")
    assert (dec26["long_t"], dec26["short_t"]) == (Decimal("50000"), Decimal("20000"))
    assert dec26["trade_ids"] == ["1", "2"] and dec26["expired"] is True
    assert rows[("A", "EUA", "Dec-27")]["net_t"] == Decimal("5000")
    assert rows[("A", "EUA", "Dec-27")]["expired"] is False
    assert rows[("A", "UKA", "Dec-26")]["unit"] == "GBP/t"
    assert rows[("B", "EUA", "Dec-26")]["net_t"] == Decimal("7000")
    # An auction is spot at its settlement date; the part not yet delivered is said.
    spot = rows[("A", "EUA", "spot")]
    assert spot["net_t"] == Decimal("2000") and spot["pending_delivery_t"] == Decimal("4000")
    assert spot["kind"] == "spot" and spot["contract_year"] == 2026


def test_an_option_is_never_in_the_net_and_is_shown_by_notional_without_a_delta() -> None:
    legs = [
        _leg("1", "BUY", "100000", instrument="option", option_type="call", strike=Decimal(80)),
        _leg("2", "SELL", "40000", instrument="option", option_type="call", strike=Decimal(90)),
        _leg("3", "BUY", "10000", instrument="option", option_type="put", strike=Decimal(60)),
        _leg("4", "BUY", "1000"),
    ]
    assert [r["net_t"] for r in carbon.net_positions(legs, TODAY)] == [Decimal("1000")]
    calls, puts = carbon.option_notionals(legs)
    assert (calls["option_type"], calls["contract"]) == ("call", "Dec-26")
    assert (calls["long_notional_t"], calls["short_notional_t"]) == (
        Decimal("100000"), Decimal("40000")
    )
    assert (calls["strike_low"], calls["strike_high"]) == (Decimal(80), Decimal(90))
    assert puts["option_type"] == "put" and puts["short_notional_t"] == 0
    assert calls["delta"] is None and calls["delta_note"] == "delta not computed"
    assert calls["unit"] == "EUR/t"


def test_no_deal_means_no_row() -> None:
    assert carbon.net_positions([], TODAY) == [] and carbon.option_notionals([]) == []
