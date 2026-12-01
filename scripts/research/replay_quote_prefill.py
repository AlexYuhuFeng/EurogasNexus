"""Offline replay of normalized top-of-book fixtures for draft-price qualification."""

from __future__ import annotations

import argparse
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    instrument: str = Field(min_length=1)
    source: str = Field(min_length=1)
    price_unit: str = Field(min_length=1)
    size_unit: str = Field(min_length=1)
    sequence: int = Field(ge=0)
    snapshot: bool = False
    available_at: AwareDatetime
    observed_at: AwareDatetime
    bid: Decimal = Field(allow_inf_nan=False)
    ask: Decimal = Field(allow_inf_nan=False)
    bid_size: Decimal = Field(ge=0, allow_inf_nan=False)
    ask_size: Decimal = Field(ge=0, allow_inf_nan=False)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    instrument: str = Field(min_length=1)
    source: str = Field(min_length=1)
    price_unit: str = Field(min_length=1)
    size_unit: str = Field(min_length=1)
    side: Literal["buy", "sell"]
    quantity: Decimal = Field(gt=0, allow_inf_nan=False)
    as_of: AwareDatetime
    max_age_seconds: int = Field(gt=0)


def assess(request: Request, quotes: list[Quote]) -> dict:
    """Evaluate one feed/instrument in capture order against a fixed decision clock."""
    latest = None
    synchronized = False
    reason = "missing_quote"
    for quote in quotes:
        if (quote.instrument, quote.source) != (request.instrument, request.source):
            continue
        if quote.available_at > request.as_of:
            continue
        if latest is not None:
            if quote.available_at < latest.available_at:
                raise ValueError("available timestamps must be nondecreasing within the stream")
            if quote.sequence <= latest.sequence:
                if quote.sequence == latest.sequence and (
                    quote.model_dump(exclude={"available_at"})
                    != latest.model_dump(exclude={"available_at"})
                ):
                    synchronized = False
                    reason = "conflicting_sequence"
                continue
        if quote.snapshot:
            synchronized = True
        elif latest is None or quote.sequence != latest.sequence + 1:
            synchronized = False
            reason = "sequence_gap"
        latest = quote

    result = {
        "mode": "research_replay",
        "as_of": request.as_of.isoformat(),
        "instrument": request.instrument,
        "source": request.source,
        "side": request.side,
        "price_unit": request.price_unit,
        "size_unit": request.size_unit,
        "quantity": str(request.quantity),
        "candidate_limit": None,
        "human_confirmation_required": True,
    }
    if latest is None or not synchronized:
        return {**result, "status": reason}
    evidence = {
        "sequence": latest.sequence,
        "observed_at": latest.observed_at.isoformat(),
        "available_at": latest.available_at.isoformat(),
    }
    if (latest.price_unit, latest.size_unit) != (request.price_unit, request.size_unit):
        return {**result, **evidence, "status": "unit_mismatch"}
    if latest.observed_at > latest.available_at or latest.bid > latest.ask:
        return {**result, **evidence, "status": "invalid_quote"}
    if request.as_of - latest.observed_at > timedelta(seconds=request.max_age_seconds):
        return {**result, **evidence, "status": "stale_quote"}
    price, size = (
        (latest.ask, latest.ask_size) if request.side == "buy" else (latest.bid, latest.bid_size)
    )
    if request.quantity > size:
        return {**result, **evidence, "status": "insufficient_top_of_book_size"}
    return {**result, **evidence, "status": "candidate", "candidate_limit": str(price)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("quotes", type=Path, help="JSON array of synthetic normalized quote events")
    args = parser.parse_args()
    request = Request.model_validate_json(args.request.read_bytes())
    quotes = TypeAdapter(list[Quote]).validate_json(args.quotes.read_bytes())
    print(json.dumps(assess(request, quotes), indent=2))


if __name__ == "__main__":
    main()
