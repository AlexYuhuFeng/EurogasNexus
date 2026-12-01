"""Prepare a Nexus-owned offline review file for a mapped Joule instrument."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter

from scripts.research.replay_quote_prefill import Quote, Request, assess


class JouleInstrument(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    nexus_instrument: str = Field(min_length=1)
    joule_instrument_id: str = Field(min_length=1)
    price_unit: str = Field(min_length=1)
    tick_size: Decimal = Field(gt=0, allow_inf_nan=False)


def prepare(
    request: Request,
    quotes: list[Quote],
    mapping: JouleInstrument,
    expires_at: AwareDatetime,
) -> dict:
    """Qualify a candidate and render a local draft using an explicit instrument map."""
    if mapping.nexus_instrument != request.instrument:
        raise ValueError("instrument mapping does not match the requested contract")
    if mapping.price_unit != request.price_unit or request.size_unit != "lot":
        raise ValueError("price unit must match the listing and size must be in lots")
    if request.quantity != request.quantity.to_integral_value():
        raise ValueError("quantity must be a whole number of lots")
    if expires_at.utcoffset() is None or expires_at <= request.as_of:
        raise ValueError("expiry must be timezone-aware and after the decision time")
    evidence = assess(request, quotes)
    candidate = evidence["candidate_limit"]
    if candidate is None:
        return {"assessment": evidence, "draft": None}
    price_num, price_den = Decimal(candidate).as_integer_ratio()
    tick_num, tick_den = mapping.tick_size.as_integer_ratio()
    if (price_num * tick_den) % (price_den * tick_num):
        raise ValueError("candidate limit does not align with the mapped tick size")
    return {
        "assessment": evidence,
        "draft": {
            "format": "nexus-joule-review/v1",
            "state": "research_review_only",
            "instrument_id": mapping.joule_instrument_id,
            "side": request.side,
            "lots": int(request.quantity),
            "limit_price": candidate,
            "price_unit": mapping.price_unit,
            "expires_at": expires_at.isoformat(),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "quotes", "mapping"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--expires-at", required=True)
    args = parser.parse_args()
    request = Request.model_validate_json(args.request.read_bytes())
    quotes = TypeAdapter(list[Quote]).validate_json(args.quotes.read_bytes())
    mapping = JouleInstrument.model_validate_json(args.mapping.read_bytes())
    expires_at = TypeAdapter(AwareDatetime).validate_python(args.expires_at)
    print(json.dumps(prepare(request, quotes, mapping, expires_at), indent=2))


if __name__ == "__main__":
    main()
