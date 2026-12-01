from datetime import UTC, datetime, timedelta

import pytest

from scripts.research.parquet_quote_replay import replay, write_quotes
from scripts.research.replay_quote_prefill import Quote, Request, assess

pytest.importorskip("duckdb")
pytest.importorskip("pyarrow")

NOW = datetime(2026, 11, 30, 15, tzinfo=UTC)


def test_replay_matches_json_at_each_decision_time(tmp_path):
    stream = {
        "instrument": "fixture-TTF-Jan27",
        "source": "synthetic",
        "price_unit": "EUR/MWh",
        "size_unit": "lot",
    }
    quotes = [
        Quote(
            **(stream if sequence != 8 else {**stream, "source": "other"}),
            sequence=sequence,
            snapshot=snapshot,
            observed_at=NOW + timedelta(seconds=offset),
            available_at=NOW + timedelta(seconds=offset),
            bid="29",
            ask=ask,
            bid_size="4",
            ask_size="4",
        )
        for sequence, snapshot, offset, ask in [
            (1, True, 0, "30.1234567890123456789"),
            (3, False, 1, "31"),
            (8, True, 1, "39"),
            (4, True, 2, "32"),
        ]
    ]
    path = tmp_path / "quotes.parquet"
    write_quotes(path, quotes)
    for offset, status, price in [
        (-1, "missing_quote", None),
        (0, "candidate", "30.1234567890123456789"),
        (1, "sequence_gap", None),
        (2, "candidate", "32"),
    ]:
        request = Request(
            **stream,
            as_of=NOW + timedelta(seconds=offset),
            side="buy",
            quantity="4",
            max_age_seconds=5,
        )
        result = replay(path, request)
        assert result == assess(request, quotes)
        assert (result["status"], result["candidate_limit"]) == (status, price)
