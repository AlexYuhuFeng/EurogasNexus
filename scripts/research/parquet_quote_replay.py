"""Store and query synthetic quote replay fixtures with Arrow and DuckDB."""

import argparse
import json
from datetime import UTC
from decimal import Decimal
from pathlib import Path

from pydantic import TypeAdapter

from scripts.research.replay_quote_prefill import Quote, Request, assess

_QUOTE_LIST = TypeAdapter(list[Quote])


def write_quotes(path: Path, quotes: list[Quote]) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    timestamp = pa.timestamp("us", tz="UTC")
    schema = pa.schema(
        [
            ("ordinal", pa.int64()),
            ("instrument", pa.string()),
            ("source", pa.string()),
            ("price_unit", pa.string()),
            ("size_unit", pa.string()),
            ("sequence", pa.int64()),
            ("snapshot", pa.bool_()),
            ("observed_at", timestamp),
            ("available_at", timestamp),
            # Serialize Decimal verbatim so the format imposes no additional scale limit.
            ("bid", pa.string()),
            ("ask", pa.string()),
            ("bid_size", pa.string()),
            ("ask_size", pa.string()),
        ]
    )
    rows = []
    for ordinal, quote in enumerate(quotes):
        row = {
            name: str(value) if isinstance(value, Decimal) else value
            for name, value in quote.model_dump().items()
        }
        rows.append({"ordinal": ordinal, **row})
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)


def replay(path: Path, request: Request) -> dict:
    import duckdb

    with duckdb.connect() as connection:
        cursor = connection.execute(
            """
            SELECT * EXCLUDE (ordinal, observed_at, available_at),
                   timezone('UTC', observed_at) AS observed_at,
                   timezone('UTC', available_at) AS available_at
            FROM read_parquet(?)
            WHERE instrument = ? AND source = ? AND available_at <= ?
            ORDER BY ordinal
            """,
            [str(path), request.instrument, request.source, request.as_of],
        )
        fields = [field[0] for field in cursor.description]
        rows = [dict(zip(fields, row, strict=True)) for row in cursor.fetchall()]
        for row in rows:
            for field in ("observed_at", "available_at"):
                row[field] = row[field].replace(tzinfo=UTC)
        quotes = _QUOTE_LIST.validate_python(rows)
    return assess(request, quotes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("pack", help="Convert a synthetic JSON fixture to Parquet")
    pack.add_argument("quotes", type=Path)
    pack.add_argument("parquet", type=Path)
    run = commands.add_parser("replay", help="Assess one request as of its decision timestamp")
    run.add_argument("request", type=Path)
    run.add_argument("parquet", type=Path)
    args = parser.parse_args()
    if args.command == "pack":
        write_quotes(args.parquet, _QUOTE_LIST.validate_json(args.quotes.read_bytes()))
    else:
        request = Request.model_validate_json(args.request.read_bytes())
        print(json.dumps(replay(args.parquet, request), indent=2))


if __name__ == "__main__":
    main()
