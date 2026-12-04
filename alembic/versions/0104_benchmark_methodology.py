"""Benchmark methodology versions: what a benchmark prices and how a period's value is formed.

Expand-only: one new table, ``benchmark_methodology_versions``, one row per approved version of
one series' methodology (the typed ``benchmark-methodology/v1`` body, since when it is in force,
who recorded it and the approved proposal when a second person approved it, P-17). Firm-wide,
append-only; nothing else changes. Chained after ``0103_beach_delivery``.
"""

import sqlalchemy as sa

from alembic import op

revision = "0104_benchmark_methodology"
down_revision = "0103_beach_delivery"
branch_labels = None
depends_on = None
# Reversibility, printed by the gated upgrade (scripts/ops/upgrade_database.py).
reversibility = "reversible"
reversibility_note = (
    "The downgrade drops the recorded methodology versions; reads fall back to the shipped "
    "baseline. Export them first if they are still needed: the audit log keeps who recorded "
    "and approved each one."
)

_TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "benchmark_methodology_versions",
        sa.Column("row_id", sa.String(40), primary_key=True),
        sa.Column("series", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("body_json", sa.JSON(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("recorded_by", sa.String(128), nullable=False),
        sa.Column("recorded_at_utc", _TS, nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("change_id", sa.String(40), nullable=True),
        sa.Column("approved_by", sa.String(128), nullable=True),
        sa.Column("notice_sha256", sa.String(64), nullable=True),
        sa.Column("model_drafted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("series", "version", name="uq_benchmark_methodology_version"),
    )
    op.create_index("ix_benchmark_methodology_series", "benchmark_methodology_versions",
                    ["series"])


def downgrade() -> None:
    op.drop_index("ix_benchmark_methodology_series", table_name="benchmark_methodology_versions")
    op.drop_table("benchmark_methodology_versions")
