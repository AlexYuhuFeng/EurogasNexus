from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from scripts.research.replay_quote_prefill import Quote, Request, assess

NOW = datetime(2026, 11, 30, 15, tzinfo=UTC)


def quote(sequence=1, snapshot=True, **overrides):
    return Quote.model_validate(
        {
            "instrument": "fixture-TTF-Jan27",
            "source": "synthetic",
            "price_unit": "EUR/MWh",
            "size_unit": "lot",
            "sequence": sequence,
            "snapshot": snapshot,
            "available_at": NOW,
            "observed_at": NOW,
            "bid": "31.25",
            "ask": "31.30",
            "bid_size": "10",
            "ask_size": "10",
            **overrides,
        }
    )


def request(**overrides):
    return Request.model_validate(
        {
            "instrument": "fixture-TTF-Jan27",
            "source": "synthetic",
            "price_unit": "EUR/MWh",
            "size_unit": "lot",
            "side": "buy",
            "quantity": "4",
            "as_of": NOW,
            "max_age_seconds": 5,
            **overrides,
        }
    )


def test_select_side_and_exclude_future_and_other_source():
    quotes = [
        quote(),
        quote(2, source="other", ask="39"),
        quote(3, available_at=NOW + timedelta(seconds=1), ask="40"),
    ]
    assert assess(request(), quotes)["candidate_limit"] == "31.30"
    assert assess(request(side="sell"), quotes)["candidate_limit"] == "31.25"


def test_gap_blocks_until_new_snapshot_and_duplicate_is_idempotent():
    initial = quote()
    gap = [initial, initial, quote(3, False), quote(4, False)]
    assert assess(request(), gap)["status"] == "sequence_gap"
    result = assess(request(), [*gap, quote(5)])
    assert result["status"] == "candidate" and result["sequence"] == 5


@pytest.mark.parametrize(
    ("quotes", "status"),
    [
        ([], "missing_quote"),
        ([quote(price_unit="GBP/MWh")], "unit_mismatch"),
        ([quote(observed_at=NOW - timedelta(seconds=6))], "stale_quote"),
        ([quote(observed_at=NOW + timedelta(seconds=1))], "invalid_quote"),
        ([quote(bid=Decimal("34"))], "invalid_quote"),
        ([quote(ask_size="3")], "insufficient_top_of_book_size"),
        ([quote(), quote(ask="32")], "conflicting_sequence"),
    ],
)
def test_withholds_unverified_price(quotes, status):
    result = assess(request(), quotes)
    assert result["status"] == status
    assert result["candidate_limit"] is None
