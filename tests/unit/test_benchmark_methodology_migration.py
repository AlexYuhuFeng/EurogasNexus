"""Migration 0104 on SQLite: the methodology versions table, both ways, matching the model."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

VERSIONS = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def test_chain_up_down_and_model_match():
    from eurogas_nexus.db.models import BenchmarkMethodologyRecord

    spec = importlib.util.spec_from_file_location(
        "tests.migration_0104", VERSIONS / "0104_benchmark_methodology.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.down_revision == "0103_beach_delivery"
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    with engine.begin() as connection:
        module.op = Operations(MigrationContext.configure(connection=connection))
        module.upgrade()
        columns = {c["name"] for c in inspect(connection).get_columns(
            "benchmark_methodology_versions")}
        assert columns == set(BenchmarkMethodologyRecord.__table__.columns.keys())
        module.downgrade()
        assert inspect(connection).get_table_names() == []
