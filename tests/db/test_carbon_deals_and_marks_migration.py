"""Revision 0004 adds the carbon deals and marks tables only; its downgrade protects rows.

SQLite, no server: the tables the migration creates are the ones the models declare (the baseline
test compares the whole schema with ``create_all``); here the revision's own behaviour.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, text

from alembic import command
from eurogas_nexus.application.database_upgrade import alembic_config

REVISION = "0004_carbon_deals_and_marks"
PREVIOUS = "0003_marine_rules_berth_position"
NOW = datetime(2026, 12, 19, tzinfo=UTC)


def _tables(url: str) -> set[str]:
    engine = create_engine(url)
    with engine.connect() as connection:
        names = set(
            connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).scalars()
        )
    engine.dispose()
    return names


def _deal(connection, key: str = "k") -> None:
    connection.execute(
        text(
            "INSERT INTO carbon_deals (deal_key, system, trade_id, book_id, status, allowance, "
            "instrument, side, quantity_t, price_unit, price_currency, trade_date, delivery_date, "
            "contract_year, content_digest, file_name, first_read_at_utc, changed_at_utc) VALUES "
            "(:k, 'E', 't', 'b', 'booked', 'EUA', 'future', 'BUY', 1, 'EUR/t', 'EUR', :d, :d, "
            "2026, 'x', 'f.csv', :now, :now)"
        ),
        {"k": key, "d": date(2026, 12, 14), "now": NOW},
    )


def test_the_revision_adds_only_its_tables_and_the_downgrade_removes_them(tmp_path) -> None:
    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, PREVIOUS)
    before = _tables(url)
    assert not {"carbon_deals", "carbon_marks"} & before
    command.upgrade(config, REVISION)
    assert _tables(url) - before == {"carbon_deals", "carbon_marks"}
    command.downgrade(config, PREVIOUS)
    assert _tables(url) == before


@pytest.mark.parametrize("table", ["carbon_deals", "carbon_marks"])
def test_the_downgrade_refuses_while_a_table_holds_a_row(tmp_path, table) -> None:
    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, REVISION)
    engine = create_engine(url)
    with engine.begin() as connection:
        if table == "carbon_deals":
            _deal(connection)
        else:
            connection.execute(
                text(
                    "INSERT INTO carbon_marks (mark_key, system, allowance, contract, mark_date, "
                    "price, price_unit, source, content_digest, file_name, first_read_at_utc, "
                    "changed_at_utc) VALUES ('k', 'E', 'EUA', 'spot', :d, 70, 'EUR/t', 's', 'x', "
                    "'f.csv', :now, :now)"
                ),
                {"d": date(2026, 12, 18), "now": NOW},
            )
    with pytest.raises(RuntimeError, match=f"{table} holds rows"):
        command.downgrade(config, PREVIOUS)
    with engine.connect() as connection:
        assert connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar() == 1
        stamp = connection.exec_driver_sql("SELECT version_num FROM alembic_version")
        assert stamp.scalar() == REVISION
    engine.dispose()


def test_a_deal_key_is_unique_and_the_position_index_exists(tmp_path) -> None:
    from sqlalchemy.exc import IntegrityError

    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    command.upgrade(alembic_config(url), REVISION)
    engine = create_engine(url)
    with engine.begin() as connection:
        _deal(connection, "same")
    with pytest.raises(IntegrityError), engine.begin() as connection:
        _deal(connection, "same")
    with engine.connect() as connection:
        indexes = set(
            connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name LIKE 'carbon_%'"
            ).scalars()
        )
    assert {"ix_carbon_deals_position", "ix_carbon_deals_day", "ix_carbon_marks_read"} <= indexes
    engine.dispose()
