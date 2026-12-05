"""Recording a gas-day status on real PostgreSQL: simultaneous identical records store one.

Review round 3, R3: four identical batch records sent at once stored four events and four
audit rows (each read "nothing recorded yet" before any had written). Each (gas day, line) is
now held by a PostgreSQL advisory transaction lock for the writer's transaction, so the second
writer reads the first one's record and stores nothing. No new table.

The caller's gas day is a fixed one-line view here: what is under test is the read-then-write
of the record, on the database that runs it. The read is slowed so that, without the lock, the
four writers would all read before any wrote.

Skipped unless an explicit PostgreSQL URL is configured (``EUROGAS_NEXUS_TEST_POSTGRES_URL`` or
``RUNTIME_STORE_DATABASE_URL``).
"""

from __future__ import annotations

import os
import threading
import time
from datetime import UTC, date, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import eurogas_nexus.db.models  # noqa: F401  (registers every table)
from eurogas_nexus.application import gas_day_checklist
from eurogas_nexus.application.caller import Caller
from eurogas_nexus.db.base import Base
from eurogas_nexus.db.models import AuditEventRecord, GasDayNominationEventRecord
from eurogas_nexus.domain.portfolio.gas_day_balance import IN, GasDayLine, HubBalance
from eurogas_nexus.security.identity import AuthenticatedPrincipal

_POSTGRES_URL = os.environ.get("EUROGAS_NEXUS_TEST_POSTGRES_URL") or os.environ.get(
    "RUNTIME_STORE_DATABASE_URL", ""
)
pytestmark = pytest.mark.skipif(
    not _POSTGRES_URL.startswith("postgresql"),
    reason="Explicit PostgreSQL test URL required; the test uses a disposable schema.",
)

DAY = date(2026, 12, 4)
NOW = datetime(2026, 12, 3, 20, tzinfo=UTC)
REF = "contract:pg-concurrency-1"
WRITERS = 4


def _caller() -> Caller:
    return Caller(AuthenticatedPrincipal(
        principal_id="p-pg", name="pg.trader", principal_type="USER", role="ANALYST",
        status="ACTIVE", data_scopes=("*",), roles=("ANALYST",)))


def _view():
    line = GasDayLine(ref=REF, hub="NBP", book_id="pg-book", direction=IN, kind="supply",
                      label="Concurrency supply", mwh=1_000.0, basis="contract_quantity")
    return SimpleNamespace(days=[DAY], balances={DAY: {"NBP": HubBalance("NBP", [line])}},
                           contracts={})


@pytest.fixture()
def engine():
    from eurogas_nexus.db.session import get_engine

    url = make_url(_POSTGRES_URL)
    engine = get_engine(url.render_as_string(hide_password=False), statement_timeout=None)
    schema = f"gdlock_{uuid4().hex}"

    @event.listens_for(engine, "connect")
    def _search_path(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute(f'SET search_path TO "{schema}"')
        cursor.close()
        dbapi_connection.commit()

    with engine.connect() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.commit()
    with engine.connect() as connection:
        Base.metadata.create_all(connection, tables=[
            GasDayNominationEventRecord.__table__, AuditEventRecord.__table__])
        connection.commit()
    try:
        yield engine
    finally:
        engine.dispose()
        cleanup = get_engine(url.render_as_string(hide_password=False), statement_timeout=None)
        with cleanup.connect() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            connection.commit()
        cleanup.dispose()


def test_four_identical_records_at_once_store_one_event_and_one_audit_row(engine, monkeypatch):
    monkeypatch.setattr(gas_day_checklist, "_record_view", lambda *_args, **_kw: _view())
    read = gas_day_checklist.latest_events

    def slow_read(*args, **kwargs):
        found = read(*args, **kwargs)
        time.sleep(0.3)  # without the lock, every writer reads before any writes
        return found

    monkeypatch.setattr(gas_day_checklist, "latest_events", slow_read)
    items = [{"gas_day": DAY, "line_ref": REF, "step": "nomination", "status": "sent",
              "quantity_mwh": 1_000.0, "note": None}]
    start = threading.Barrier(WRITERS)
    outcomes: list[str] = []
    errors: list[BaseException] = []

    def write() -> None:
        try:
            with Session(engine) as session:
                start.wait()
                result = gas_day_checklist.record_statuses(
                    session, _caller(), items=items, now=NOW)
                session.commit()
            outcomes.append(result["lines"][0]["outcome"])
        except BaseException as exc:  # noqa: BLE001 - reported below
            errors.append(exc)

    threads = [threading.Thread(target=write) for _ in range(WRITERS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == []
    assert sorted(outcomes) == ["recorded", *["unchanged"] * (WRITERS - 1)]
    with Session(engine) as session:
        assert session.query(GasDayNominationEventRecord).filter(
            GasDayNominationEventRecord.line_ref == REF).count() == 1
        assert session.query(AuditEventRecord).filter(
            AuditEventRecord.action == "gas_day.status.record").count() == 1
