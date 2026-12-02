"""Embedded in-process DuckDB OLAP engine for multi-year gas market analytics (ADR Decision 43).

Provides vectorized columnar SQL queries over daily hub closes and Parquet snapshots
without introducing any separate database server or persistent store of record
(PostgreSQL/Alembic remains the sole transactional system of record).

Capabilities:
* ``cross_hub_spread_summary``: multi-year cross-hub basis quantiles (p05/p25/p50/p75/p95),
  mean, standard deviation, live z-score, min/max, and Pearson correlation.
* ``seasonal_spread_quantiles``: Summer-Winter calendar spread historical distribution and
  percentile rank of the latest spread.
* ``rolling_correlation_matrix``: pairwise daily-return correlation matrix across European
  gas hubs over a configurable lookback window.
* ``export_parquet`` / ``load_parquet``: zero-copy columnar Parquet cold-tier snapshots.
"""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

try:
    import duckdb
except ImportError:  # pragma: no cover - optional [research] extra on musllinux/Alpine images
    duckdb = None  # type: ignore[assignment]


@dataclass(frozen=True)
class DailyClosePoint:
    """One normalized daily close row in EUR/MWh for columnar OLAP analytics."""

    day: date
    hub: str
    tenor: str
    price_eur_mwh: float
    source_system: str = ""


@dataclass(frozen=True)
class CrossHubSpreadSummary:
    """Vectorized multi-year cross-hub spread distribution and z-score."""

    hub_a: str
    hub_b: str
    tenor: str
    observations: int
    latest_day: date | None
    latest_spread_eur_mwh: float | None
    mean_eur_mwh: float | None
    std_eur_mwh: float | None
    min_eur_mwh: float | None
    p05_eur_mwh: float | None
    p25_eur_mwh: float | None
    median_eur_mwh: float | None
    p75_eur_mwh: float | None
    p95_eur_mwh: float | None
    max_eur_mwh: float | None
    z_score: float | None
    percentile_rank_pct: float | None
    price_correlation: float | None
    query_ms: float

    def as_dict(self) -> dict[str, Any]:
        def _r(val: float | None, digits: int = 4) -> float | None:
            return None if val is None else round(val, digits)

        return {
            "hub_a": self.hub_a,
            "hub_b": self.hub_b,
            "tenor": self.tenor,
            "observations": self.observations,
            "latest_day": self.latest_day.isoformat() if self.latest_day else None,
            "latest_spread_eur_mwh": _r(self.latest_spread_eur_mwh),
            "mean_eur_mwh": _r(self.mean_eur_mwh),
            "std_eur_mwh": _r(self.std_eur_mwh),
            "min_eur_mwh": _r(self.min_eur_mwh),
            "p05_eur_mwh": _r(self.p05_eur_mwh),
            "p25_eur_mwh": _r(self.p25_eur_mwh),
            "median_eur_mwh": _r(self.median_eur_mwh),
            "p75_eur_mwh": _r(self.p75_eur_mwh),
            "p95_eur_mwh": _r(self.p95_eur_mwh),
            "max_eur_mwh": _r(self.max_eur_mwh),
            "z_score": _r(self.z_score, 3),
            "percentile_rank_pct": _r(self.percentile_rank_pct, 2),
            "price_correlation": _r(self.price_correlation, 4),
            "query_ms": round(self.query_ms, 2),
        }


@dataclass(frozen=True)
class CorrelationMatrixResult:
    """Pairwise daily-change correlation matrix across hubs over a lookback window."""

    tenor: str
    hubs: tuple[str, ...]
    lookback_days: int
    matrix: tuple[tuple[float | None, ...], ...]
    query_ms: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenor": self.tenor,
            "hubs": list(self.hubs),
            "lookback_days": self.lookback_days,
            "matrix": [
                [None if v is None else round(v, 4) for v in row] for row in self.matrix
            ],
            "query_ms": round(self.query_ms, 2),
        }


class DuckDbMarketOlap:
    """Ephemeral in-process DuckDB OLAP workspace for historical gas market analytics."""

    def __init__(self, *, threads: int = 2) -> None:
        if duckdb is None:  # pragma: no cover - optional [research] extra
            raise RuntimeError(
                "duckdb is not installed; install the optional 'eurogas-nexus[research]' extra "
                "on glibc Linux, macOS, or Windows to run embedded DuckDB OLAP queries."
            )
        self._conn = duckdb.connect(database=":memory:")
        self._conn.execute(f"PRAGMA threads={max(1, int(threads))}")
        self._conn.execute(
            """
            CREATE TABLE daily_closes (
                day DATE NOT NULL,
                hub VARCHAR NOT NULL,
                tenor VARCHAR NOT NULL,
                price_eur_mwh DOUBLE NOT NULL,
                source_system VARCHAR NOT NULL DEFAULT ''
            )
            """
        )

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> DuckDbMarketOlap:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def load_daily_closes(self, rows: Iterable[DailyClosePoint]) -> int:
        """Bulk-insert normalized daily close rows into the in-memory columnar table."""

        batch = [
            (r.day, r.hub.upper(), r.tenor.upper(), float(r.price_eur_mwh), r.source_system)
            for r in rows
        ]
        if not batch:
            return 0
        self._conn.executemany(
            "INSERT INTO daily_closes VALUES (?, ?, ?, ?, ?)",
            batch,
        )
        return len(batch)

    def export_parquet(self, target_path: str | Path) -> Path:
        """Write current analytical table to a compressed columnar Parquet snapshot."""

        out = Path(target_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        escaped = str(out).replace("'", "''")
        self._conn.execute(
            f"COPY daily_closes TO '{escaped}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
        return out

    def load_parquet(self, parquet_path: str | Path) -> int:
        """Load a Parquet snapshot into the in-memory table via DuckDB's vectorized reader."""

        src = Path(parquet_path)
        if not src.exists():
            raise FileNotFoundError(f"Parquet snapshot not found: {src}")
        escaped = str(src).replace("'", "''")
        before = int(self._conn.execute("SELECT COUNT(*) FROM daily_closes").fetchone()[0])
        self._conn.execute(
            f"INSERT INTO daily_closes "
            f"SELECT day, UPPER(hub), UPPER(tenor), CAST(price_eur_mwh AS DOUBLE), "
            f"COALESCE(source_system, '') FROM read_parquet('{escaped}')"
        )
        after = int(self._conn.execute("SELECT COUNT(*) FROM daily_closes").fetchone()[0])
        return after - before

    def cross_hub_spread_summary(
        self,
        hub_a: str,
        hub_b: str,
        tenor: str,
        *,
        lookback_days: int | None = None,
    ) -> CrossHubSpreadSummary:
        """Compute multi-year basis spread (hub_a - hub_b) quantiles, z-score & correlation."""

        t0 = time.perf_counter()
        ha, hb, tn = hub_a.upper(), hub_b.upper(), tenor.upper()
        date_filter = ""
        params: list[Any] = [ha, tn, hb, tn]
        if lookback_days is not None and lookback_days > 0:
            date_filter = (
                "WHERE a.day >= (SELECT MAX(day) FROM daily_closes) - INTERVAL (?) DAY"
            )
            params.append(int(lookback_days))

        row = self._conn.execute(
            f"""
            WITH a AS (
                SELECT day, AVG(price_eur_mwh) AS pa
                FROM daily_closes
                WHERE hub = ? AND tenor = ?
                GROUP BY day
            ),
            b AS (
                SELECT day, AVG(price_eur_mwh) AS pb
                FROM daily_closes
                WHERE hub = ? AND tenor = ?
                GROUP BY day
            ),
            joined AS (
                SELECT a.day, a.pa, b.pb, (a.pa - b.pb) AS spread
                FROM a
                INNER JOIN b ON a.day = b.day
                {date_filter}
            ),
            latest AS (
                SELECT day AS latest_day, spread AS latest_spread
                FROM joined
                ORDER BY day DESC
                LIMIT 1
            )
            SELECT
                COUNT(*)::BIGINT AS obs,
                MAX(latest.latest_day) AS latest_day,
                MAX(latest.latest_spread) AS latest_spread,
                AVG(j.spread) AS mean_s,
                STDDEV_SAMP(j.spread) AS std_s,
                MIN(j.spread) AS min_s,
                QUANTILE_CONT(j.spread, 0.05) AS p05,
                QUANTILE_CONT(j.spread, 0.25) AS p25,
                QUANTILE_CONT(j.spread, 0.50) AS p50,
                QUANTILE_CONT(j.spread, 0.75) AS p75,
                QUANTILE_CONT(j.spread, 0.95) AS p95,
                MAX(j.spread) AS max_s,
                CORR(j.pa, j.pb) AS price_corr,
                100.0 * AVG(CASE WHEN j.spread <= latest.latest_spread THEN 1.0 ELSE 0.0 END)
                    AS pct_rank
            FROM joined j
            CROSS JOIN latest
            """,
            params,
        ).fetchone()

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if not row or int(row[0] or 0) == 0:
            return CrossHubSpreadSummary(
                hub_a=ha,
                hub_b=hb,
                tenor=tn,
                observations=0,
                latest_day=None,
                latest_spread_eur_mwh=None,
                mean_eur_mwh=None,
                std_eur_mwh=None,
                min_eur_mwh=None,
                p05_eur_mwh=None,
                p25_eur_mwh=None,
                median_eur_mwh=None,
                p75_eur_mwh=None,
                p95_eur_mwh=None,
                max_eur_mwh=None,
                z_score=None,
                percentile_rank_pct=None,
                price_correlation=None,
                query_ms=elapsed_ms,
            )

        latest_spread = float(row[2]) if row[2] is not None else None
        mean_s = float(row[3]) if row[3] is not None else None
        std_s = float(row[4]) if row[4] is not None else None
        z_score = (
            (latest_spread - mean_s) / std_s
            if latest_spread is not None and mean_s is not None and std_s and std_s > 1e-12
            else None
        )
        return CrossHubSpreadSummary(
            hub_a=ha,
            hub_b=hb,
            tenor=tn,
            observations=int(row[0]),
            latest_day=row[1],
            latest_spread_eur_mwh=latest_spread,
            mean_eur_mwh=mean_s,
            std_eur_mwh=std_s,
            min_eur_mwh=float(row[5]) if row[5] is not None else None,
            p05_eur_mwh=float(row[6]) if row[6] is not None else None,
            p25_eur_mwh=float(row[7]) if row[7] is not None else None,
            median_eur_mwh=float(row[8]) if row[8] is not None else None,
            p75_eur_mwh=float(row[9]) if row[9] is not None else None,
            p95_eur_mwh=float(row[10]) if row[10] is not None else None,
            max_eur_mwh=float(row[11]) if row[11] is not None else None,
            z_score=z_score,
            percentile_rank_pct=float(row[13]) if row[13] is not None else None,
            price_correlation=float(row[12]) if row[12] is not None else None,
            query_ms=elapsed_ms,
        )

    def seasonal_spread_quantiles(
        self,
        hub: str,
        winter_tenor: str,
        summer_tenor: str,
    ) -> CrossHubSpreadSummary:
        """Compute historical Winter-minus-Summer calendar spread distribution at one hub."""

        t0 = time.perf_counter()
        h, wt, st = hub.upper(), winter_tenor.upper(), summer_tenor.upper()
        row = self._conn.execute(
            """
            WITH w AS (
                SELECT day, AVG(price_eur_mwh) AS pw
                FROM daily_closes
                WHERE hub = ? AND tenor = ?
                GROUP BY day
            ),
            s AS (
                SELECT day, AVG(price_eur_mwh) AS ps
                FROM daily_closes
                WHERE hub = ? AND tenor = ?
                GROUP BY day
            ),
            joined AS (
                SELECT w.day, w.pw, s.ps, (w.pw - s.ps) AS spread
                FROM w INNER JOIN s ON w.day = s.day
            ),
            latest AS (
                SELECT day AS latest_day, spread AS latest_spread
                FROM joined ORDER BY day DESC LIMIT 1
            )
            SELECT
                COUNT(*)::BIGINT,
                MAX(latest.latest_day),
                MAX(latest.latest_spread),
                AVG(j.spread),
                STDDEV_SAMP(j.spread),
                MIN(j.spread),
                QUANTILE_CONT(j.spread, 0.05),
                QUANTILE_CONT(j.spread, 0.25),
                QUANTILE_CONT(j.spread, 0.50),
                QUANTILE_CONT(j.spread, 0.75),
                QUANTILE_CONT(j.spread, 0.95),
                MAX(j.spread),
                CORR(j.pw, j.ps),
                100.0 * AVG(CASE WHEN j.spread <= latest.latest_spread THEN 1.0 ELSE 0.0 END)
            FROM joined j CROSS JOIN latest
            """,
            [h, wt, h, st],
        ).fetchone()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if not row or int(row[0] or 0) == 0:
            return CrossHubSpreadSummary(
                hub_a=f"{h}:{wt}",
                hub_b=f"{h}:{st}",
                tenor=f"{wt}-{st}",
                observations=0,
                latest_day=None,
                latest_spread_eur_mwh=None,
                mean_eur_mwh=None,
                std_eur_mwh=None,
                min_eur_mwh=None,
                p05_eur_mwh=None,
                p25_eur_mwh=None,
                median_eur_mwh=None,
                p75_eur_mwh=None,
                p95_eur_mwh=None,
                max_eur_mwh=None,
                z_score=None,
                percentile_rank_pct=None,
                price_correlation=None,
                query_ms=elapsed_ms,
            )

        latest_spread = float(row[2]) if row[2] is not None else None
        mean_s = float(row[3]) if row[3] is not None else None
        std_s = float(row[4]) if row[4] is not None else None
        z_score = (
            (latest_spread - mean_s) / std_s
            if latest_spread is not None and mean_s is not None and std_s and std_s > 1e-12
            else None
        )
        return CrossHubSpreadSummary(
            hub_a=f"{h}:{wt}",
            hub_b=f"{h}:{st}",
            tenor=f"{wt}-{st}",
            observations=int(row[0]),
            latest_day=row[1],
            latest_spread_eur_mwh=latest_spread,
            mean_eur_mwh=mean_s,
            std_eur_mwh=std_s,
            min_eur_mwh=float(row[5]) if row[5] is not None else None,
            p05_eur_mwh=float(row[6]) if row[6] is not None else None,
            p25_eur_mwh=float(row[7]) if row[7] is not None else None,
            median_eur_mwh=float(row[8]) if row[8] is not None else None,
            p75_eur_mwh=float(row[9]) if row[9] is not None else None,
            p95_eur_mwh=float(row[10]) if row[10] is not None else None,
            max_eur_mwh=float(row[11]) if row[11] is not None else None,
            z_score=z_score,
            percentile_rank_pct=float(row[13]) if row[13] is not None else None,
            price_correlation=float(row[12]) if row[12] is not None else None,
            query_ms=elapsed_ms,
        )

    def rolling_correlation_matrix(
        self,
        hubs: Sequence[str],
        tenor: str,
        *,
        lookback_days: int = 90,
    ) -> CorrelationMatrixResult:
        """Compute pairwise daily price-change correlation matrix across hubs via DuckDB SQL."""

        t0 = time.perf_counter()
        ordered = tuple(h.upper() for h in hubs)
        tn = tenor.upper()
        n = len(ordered)
        if n == 0:
            return CorrelationMatrixResult(
                tenor=tn,
                hubs=(),
                lookback_days=lookback_days,
                matrix=(),
                query_ms=(time.perf_counter() - t0) * 1000.0,
            )

        rows = self._conn.execute(
            """
            WITH scoped AS (
                SELECT day, hub, AVG(price_eur_mwh) AS px
                FROM daily_closes
                WHERE tenor = ?
                  AND day >= (SELECT MAX(day) FROM daily_closes) - INTERVAL (?) DAY
                GROUP BY day, hub
            ),
            rets AS (
                SELECT
                    day,
                    hub,
                    px - LAG(px) OVER (PARTITION BY hub ORDER BY day) AS dp
                FROM scoped
            )
            SELECT a.hub, b.hub, CORR(a.dp, b.dp)
            FROM rets a
            INNER JOIN rets b ON a.day = b.day
            WHERE a.dp IS NOT NULL AND b.dp IS NOT NULL
            GROUP BY a.hub, b.hub
            """,
            [tn, int(lookback_days)],
        ).fetchall()

        lookup: dict[tuple[str, str], float | None] = {}
        for ha, hb, val in rows:
            lookup[(str(ha), str(hb))] = None if val is None else float(val)

        matrix = tuple(
            tuple(
                1.0 if i == j else lookup.get((ordered[i], ordered[j]))
                for j in range(n)
            )
            for i in range(n)
        )
        return CorrelationMatrixResult(
            tenor=tn,
            hubs=ordered,
            lookback_days=lookback_days,
            matrix=matrix,
            query_ms=(time.perf_counter() - t0) * 1000.0,
        )
