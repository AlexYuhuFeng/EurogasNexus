"""Revision 0003 adds nullable columns only, and its downgrade protects the firm's records.

SQLite, no server. Every row below is invented (AGENTS.md rule 20).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, inspect, text

from alembic import command
from eurogas_nexus.application.database_upgrade import alembic_config

PREVIOUS = "0002_lng_terminal_marine_rules"
REVISION = "0003_marine_rules_berth_position"
RULE_COLUMNS = {
    "berth_latitude", "berth_longitude", "position_source_title", "position_source_url",
    "position_source_date",
}
INSERT_RULE = (
    "INSERT INTO lng_terminal_marine_rules (rule_id, terminal_id, window_kind, document_title, "
    "document_url, note, review_due_on, review_status, recorded_by, recorded_at_utc{extra}) "
    "VALUES ('r1', 'invented', 'none_stated', 'invented', 'https://example.invalid/', '', :due, "
    "'CANDIDATE', 'a', :now{values})"
)


def _columns(url: str, table: str) -> set[str]:
    engine = create_engine(url)
    try:
        return {c["name"] for c in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def test_the_revision_adds_only_nullable_columns_and_the_downgrade_removes_them(tmp_path) -> None:
    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, PREVIOUS)
    rules_before = _columns(url, "lng_terminal_marine_rules")
    terms_before = _columns(url, "lng_terminal_operator_terms")
    command.upgrade(config, REVISION)
    assert _columns(url, "lng_terminal_marine_rules") - rules_before == RULE_COLUMNS
    assert _columns(url, "lng_terminal_operator_terms") - terms_before == {"permission_dated_on"}
    engine = create_engine(url)
    with engine.connect() as connection:
        info = {c["name"]: c for c in inspect(connection).get_columns("lng_terminal_marine_rules")}
    engine.dispose()
    assert all(info[name]["nullable"] for name in RULE_COLUMNS)
    command.downgrade(config, PREVIOUS)
    assert _columns(url, "lng_terminal_marine_rules") == rules_before
    assert _columns(url, "lng_terminal_operator_terms") == terms_before


def test_existing_rows_survive_the_upgrade_with_no_position(tmp_path) -> None:
    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, PREVIOUS)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(INSERT_RULE.format(extra="", values="")),
            {"due": date(2027, 1, 1), "now": datetime(2026, 12, 1, tzinfo=UTC)},
        )
    command.upgrade(config, REVISION)
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT berth_latitude, berth_longitude, position_source_title "
            "FROM lng_terminal_marine_rules"
        ).one()
    engine.dispose()
    assert tuple(row) == (None, None, None)


@pytest.mark.parametrize("what", ["berth position", "permission date"])
def test_the_downgrade_refuses_while_a_record_holds_one(tmp_path, what) -> None:
    url = f"sqlite:///{(tmp_path / 'm.sqlite').as_posix()}"
    config = alembic_config(url)
    command.upgrade(config, REVISION)
    engine = create_engine(url)
    with engine.begin() as connection:
        if what == "berth position":
            connection.execute(
                text(INSERT_RULE.format(
                    extra=", berth_latitude, berth_longitude, position_source_title",
                    values=", 50.0, 3.0, 'invented port notice'",
                )),
                {"due": date(2027, 1, 1), "now": datetime(2026, 12, 1, tzinfo=UTC)},
            )
        else:
            connection.execute(
                text(
                    "INSERT INTO lng_terminal_operator_terms (operator, permission_state, "
                    "permission_dated_on) VALUES ('invented-operator', 'permitted', :d)"
                ),
                {"d": date(2026, 12, 1)},
            )
    with pytest.raises(RuntimeError, match="export them"):
        command.downgrade(config, PREVIOUS)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == (
            REVISION
        )
    engine.dispose()
