"""Each position leg is one gas-day line: a captured physical deal is a trade, never also a
contract (review round 1, item 4: it showed twice and counted twice in the hub's net)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

from eurogas_nexus.application.gas_day import contract_lines, trade_lines
from eurogas_nexus.domain.portfolio.gas_day_balance import balance_for
from eurogas_nexus.domain.portfolio.position_ladder import PositionLeg

DAY = date(2026, 12, 4)


def _order(order_id: str, provider: str) -> SimpleNamespace:
    return SimpleNamespace(
        order_observation_id=order_id, source_system="DEAL_CAPTURE", provider_id=provider,
        delivery_start_utc=datetime(2026, 12, 4, 6, tzinfo=UTC),
        delivery_end_utc=datetime(2026, 12, 11, 6, tzinfo=UTC),
        observed_at_utc=datetime(2026, 11, 20, 9, tzinfo=UTC),
        venue="ICE Endex", account_label="Desk", contract_code="NBP BOW")


def _inputs(*legs: PositionLeg, orders=(), kinds=None) -> SimpleNamespace:
    return SimpleNamespace(legs=list(legs), orders=list(orders), contracts=[],
                           captured_counterparties={}, captured_kinds=kinds or {})


def _leg(reference: str, source: str, kind: str = "physical", mwh: float = 1000.0):
    return PositionLeg(kind=kind, hub="NBP", first_gas_day=DAY, last_gas_day=DAY,
                       mwh_per_day=mwh, reference=reference, book_id="B1", source=source)


def test_a_captured_physical_deal_is_one_trade_line_and_counts_once_in_the_net():
    inputs = _inputs(
        _leg("C-1", "contract", mwh=500.0),
        _leg("CAP-1", "capture"),
        # The ETRM trade standing for a captured deal keeps its physical class.
        _leg("ETRM-1", "trade", mwh=-200.0),
        orders=[_order("CAP-1", "DEAL_CAPTURE"), _order("ETRM-1", "ETRM")],
    )
    contracts = contract_lines(inputs, [DAY], {})
    trades = trade_lines(inputs, [DAY], date(2026, 11, 20))
    assert [line.ref for _, line in contracts] == ["contract:C-1"]
    assert sorted(line.ref for _, line in trades) == ["trade:CAP-1", "trade:ETRM-1"]
    lines = [line for _, line in (*contracts, *trades)]
    hub = balance_for(lines, [])["NBP"]
    assert round(hub.net_mwh, 1) == 500.0 + 1000.0 - 200.0


def test_a_captured_deal_classed_financial_is_not_a_gas_day_line():
    """A cash-settled swap moves no gas: it showed as a daily physical line under Trades (T18)."""

    inputs = _inputs(
        _leg("CAP-PHYS", "capture"),
        _leg("CAP-SWAP", "capture", kind="financial"),
        orders=[_order("CAP-PHYS", "DEAL_CAPTURE"), _order("CAP-SWAP", "DEAL_CAPTURE")],
        kinds={"CAP-PHYS": "physical", "CAP-SWAP": "financial"},
    )
    trades = trade_lines(inputs, [DAY], date(2026, 11, 20))
    assert [line.ref for _, line in trades] == ["trade:CAP-PHYS"]
