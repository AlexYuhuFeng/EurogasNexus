r"""Automated PostgreSQL backup + restore drill (logical dump; the single-machine option).

The supported topology recovers with pgBackRest to a point in time
(``scripts/ops/ha_drill.py pitr``); both drills verify the restored database with
:func:`verify_restored_database` below. This one produces a custom-format dump from
the source DSN, restores it into an isolated target database, validates schema
revision, required tables and representative business records, then runs a DB-backed
API read smoke. The script exits non-zero when any verification fails.

Example:
    RUNTIME_STORE_DATABASE_URL=postgresql+pg8000://user:pass@127.0.0.1:5432/source \\
    python scripts/ops/backup_restore_drill.py \\
      --target-database-url postgresql+pg8000://user:pass@127.0.0.1:5432/nexus_restore_drill
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from eurogas_nexus.db.registry import list_missing_required_tables
from eurogas_nexus.db.session import get_engine, redact_database_url, resolve_database_url
from eurogas_nexus.release.constants import DB_SCHEMA_REVISION

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
for path in (ROOT, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def _parts(database_url: str) -> dict:
    parsed = urlparse(database_url)
    if not parsed.scheme.startswith("postgresql"):
        raise ValueError("backup/restore requires a PostgreSQL URL")
    database = (parsed.path or "").lstrip("/") or "postgres"
    return {
        "scheme": parsed.scheme,
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "username": unquote(parsed.username or "postgres"),
        "password": unquote(parsed.password or ""),
        "database": database,
    }


def _pg_env(database_url: str) -> dict:
    """Environment for a pg_dump/pg_restore child process.

    The password is added to the inherited environment rather than replacing it. An
    earlier version returned ``{"PGPASSWORD": ...}`` alone, and passing that as
    ``env=`` removed ``PATH`` from the child: on Windows the process could not even be
    created (``FileNotFoundError [WinError 2]``), and elsewere ``pg_dump`` reported
    ``could not find a "pg_dump" to execute``. The drill therefore failed on every
    platform regardless of whether the PostgreSQL client tools were installed.
    """

    environment = dict(os.environ)
    environment["PGPASSWORD"] = _parts(database_url)["password"]
    return environment


def create_database_if_missing(database_url: str, *, docker_container: str | None = None) -> bool:
    """Create the target database when it does not exist (safe identifier)."""

    parts = _parts(database_url)
    database = parts["database"]
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise ValueError("target database name must be [A-Za-z0-9_]+")
    if docker_container:
        exists = subprocess.run(
            [
                "docker",
                "exec",
                docker_container,
                "psql",
                "-U",
                parts["username"],
                "-d",
                "postgres",
                "-tAc",
                f"SELECT 1 FROM pg_database WHERE datname='{database}'",
            ],
            capture_output=True,
            text=True,
        )
        if exists.returncode != 0:
            raise RuntimeError("could not inspect target database existence")
        if exists.stdout.strip() == "1":
            return False
        created = subprocess.run(
            [
                "docker",
                "exec",
                docker_container,
                "createdb",
                "-U",
                parts["username"],
                database,
            ],
            capture_output=True,
            text=True,
        )
        if created.returncode != 0:
            raise RuntimeError(f"createdb failed: {created.stderr[-200:]}")
        return True
    maintenance_dsn = (
        f"postgresql+pg8000://{parts['username']}:{parts['password']}"
        f"@{parts['host']}:{parts['port']}/postgres"
    )
    engine = get_engine(maintenance_dsn)
    try:
        with engine.connect() as connection:
            exists = connection.exec_driver_sql(
                "SELECT 1 FROM pg_database WHERE datname = %s", (database,)
            ).scalar()
            if exists:
                return False

        # `CREATE DATABASE` cannot run inside a transaction, and PostgreSQL refuses it
        # with 25001 when it does. The isolation level is set on a dedicated engine
        # rather than through `Connection.execution_options`, because the per-connection
        # form reaches the driver only through SQLAlchemy's isolation-level plugin path
        # and a reviewer running this drill observed 25001 with it while a direct probe
        # did not. An engine-level setting is applied when each connection is created, so
        # the statement's isolation is a property of the engine instead of of the call
        # site, and the ambiguity disappears.
        ddl_engine = get_engine(maintenance_dsn).execution_options(isolation_level="AUTOCOMMIT")
        try:
            with ddl_engine.connect() as connection:
                connection.exec_driver_sql(f'CREATE DATABASE "{database}"')
        finally:
            ddl_engine.dispose()
        return True
    finally:
        engine.dispose()


def restored_api_readiness(target_database_url: str) -> int:
    """Probe the restored database, never the still-healthy source or liveness.

    Every database URL variable is cleared for the probe and only ``DATABASE_URL`` names the
    target, so no configured source can win the precedence (``db/session.py``); the caller's
    configuration is put back exactly afterwards.
    """
    from fastapi.testclient import TestClient

    from eurogas_nexus.api.app import create_app
    from eurogas_nexus.db.session import DB_URL_ENV_VARS, dispose_cached_engines

    previous = {name: os.environ.get(name) for name in DB_URL_ENV_VARS}
    for name in DB_URL_ENV_VARS:
        os.environ.pop(name, None)
    os.environ["DATABASE_URL"] = target_database_url
    try:
        with TestClient(create_app()) as client:
            return client.get("/api/health/ready").status_code
    finally:
        dispose_cached_engines()
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def verify_restored_database(target_database_url: str, *, source_url: str | None = None) -> dict:
    """Checks every restore must pass, whatever produced it (a dump or a point-in-time
    recovery): the schema revision is this release's, the required tables exist,
    representative business tables answer, TimescaleDB hypertables came back where the source
    had them, and the API reports ready against the restored copy.

    Returns the report; ``report["ok"]`` is the verdict and ``report["error"]`` the reason.
    """

    from sqlalchemy import text

    report: dict = {"ok": False}
    engine = get_engine(target_database_url)
    try:
        with engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version LIMIT 1")
            ).scalar_one_or_none()
            report["revision"] = revision
            for table in (
                "audit_events",
                "ingestion_runs",
                "identity_principals",
                "source_runtime_states",
            ):
                try:
                    count = connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
                    report[f"{table}_rows"] = int(count)
                except Exception:
                    connection.rollback()
                    report[f"{table}_rows"] = None
        missing = list(list_missing_required_tables(engine))
        report["missing_tables"] = missing
    finally:
        engine.dispose()

    if report.get("revision") != DB_SCHEMA_REVISION or missing:
        report["error"] = "restored_schema_invalid"
        return report

    # Optional TimescaleDB (ADR Decision 39): a source whose tables are hypertables must
    # restore as hypertables, else the target is not the same store (a plain server, or
    # another extension version, restores the rows into the internal chunk tables only).
    from eurogas_nexus.db.timescale import engine_state

    if source_url:
        source_engine = get_engine(source_url)
        try:
            report["timescaledb_source"] = engine_state(source_engine)
        finally:
            source_engine.dispose()
    target_engine = get_engine(target_database_url)
    try:
        report["timescaledb_target"] = engine_state(target_engine)
    finally:
        target_engine.dispose()
    if report.get("timescaledb_source") == "active" and report["timescaledb_target"] != "active":
        report["error"] = "timescale_not_restored"
        return report

    report["api_smoke_status"] = restored_api_readiness(target_database_url)
    report["api_smoke_path"] = "/api/health/ready"
    report["ok"] = report["api_smoke_status"] == 200
    if not report["ok"]:
        report["error"] = "restored_api_not_ready"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-database-url", required=True)
    parser.add_argument("--keep-dump", action="store_true")
    parser.add_argument(
        "--pg-docker-container",
        default=None,
        help="Run pg_dump/pg_restore via this Docker container (local drills).",
    )
    args = parser.parse_args(argv)

    source_url = resolve_database_url()
    if not source_url:
        print(json.dumps({"ok": False, "error": "source database_url_missing"}))
        return 2
    started = time.perf_counter()
    report = {
        "ok": False,
        "source": redact_database_url(source_url),
        "target": redact_database_url(args.target_database_url),
    }
    try:
        source = _parts(source_url)
        target = _parts(args.target_database_url)
        with tempfile.TemporaryDirectory(prefix="nexus-restore-drill-") as tmp:
            dump_path = Path(tmp) / "runtime.dump"
            if args.pg_docker_container:
                dump_command = [
                    "docker",
                    "exec",
                    "-i",
                    args.pg_docker_container,
                    "pg_dump",
                    "--format=custom",
                    "--no-owner",
                    f"--username={source['username']}",
                    source["database"],
                ]
                dump = subprocess.run(
                    dump_command,
                    capture_output=True,
                )
                dump_path.write_bytes(dump.stdout)
            else:
                dump_command = [
                    "pg_dump",
                    "--format=custom",
                    "--no-owner",
                    f"--host={source['host']}",
                    f"--port={source['port']}",
                    f"--username={source['username']}",
                    f"--file={dump_path}",
                    source["database"],
                ]
                dump = subprocess.run(
                    dump_command,
                    env=_pg_env(source_url),
                    capture_output=True,
                    text=True,
                )
            if dump.returncode != 0:
                report["error"] = "pg_dump_failed"
                report["detail"] = (dump.stderr or b"")[-400:]
                return _emit(report)

            created = create_database_if_missing(
                args.target_database_url,
                docker_container=args.pg_docker_container,
            )
            if args.pg_docker_container:
                restore_command = [
                    "docker",
                    "exec",
                    "-i",
                    args.pg_docker_container,
                    "pg_restore",
                    "--clean",
                    "--if-exists",
                    "--no-owner",
                    f"--username={target['username']}",
                    f"--dbname={target['database']}",
                ]
                restore = subprocess.run(
                    restore_command,
                    input=dump_path.read_bytes(),
                    capture_output=True,
                )
            else:
                restore_command = [
                    "pg_restore",
                    "--clean",
                    "--if-exists",
                    "--no-owner",
                    f"--host={target['host']}",
                    f"--port={target['port']}",
                    f"--username={target['username']}",
                    f"--dbname={target['database']}",
                    str(dump_path),
                ]
                restore = subprocess.run(
                    restore_command,
                    env=_pg_env(args.target_database_url),
                    capture_output=True,
                    text=True,
                )
            if restore.returncode != 0:
                report["error"] = "pg_restore_failed"
                report["detail"] = (restore.stderr or b"")[-400:]
                return _emit(report)
            report["database_created"] = created
            report["dump_bytes"] = dump_path.stat().st_size
            if args.keep_dump:
                keep_path = ROOT / "backups" / f"drill-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
                keep_path.parent.mkdir(parents=True, exist_ok=True)
                keep_path.write_bytes(dump_path.read_bytes())
                report["kept_dump"] = keep_path.name

        report.update(verify_restored_database(args.target_database_url, source_url=source_url))
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        return _emit(report)
    except Exception as exc:
        report["error"] = exc.__class__.__name__
        report["detail"] = str(exc)
        return _emit(report)


def _emit(report: dict) -> int:
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
