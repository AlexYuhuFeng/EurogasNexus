"""A terminal's berth position and the date of an operator's permission, both kept by hand.

Adds nullable columns only; no row is written and nothing existing changes:

* ``lng_terminal_marine_rules``: ``berth_latitude``, ``berth_longitude`` and the source of that
  position (``position_source_title``, ``position_source_url``, ``position_source_date``): where
  the ECMWF wind and wave forecast is read for the terminal when a reviewed entry names one.
* ``lng_terminal_operator_terms``: ``permission_dated_on``, the date on the permission the firm
  holds (the reference and who recorded it were already kept).

The downgrade drops the columns and refuses while any row holds a value in one of them (those
are the firm's reviewed records). Export them first.
"""

import sqlalchemy as sa

from alembic import op

revision = "0003_marine_rules_berth_position"
down_revision = "0002_lng_terminal_marine_rules"
branch_labels = None
depends_on = None
reversibility = "conditional"
reversibility_note = (
    "The downgrade drops the berth-position columns of lng_terminal_marine_rules and "
    "permission_dated_on of lng_terminal_operator_terms; it refuses while any row holds a value "
    "in one of them, because those are the firm's reviewed records. Export them first."
)


def upgrade() -> None:
    with op.batch_alter_table("lng_terminal_marine_rules") as batch:
        batch.add_column(sa.Column("berth_latitude", sa.Float(), nullable=True))
        batch.add_column(sa.Column("berth_longitude", sa.Float(), nullable=True))
        batch.add_column(sa.Column("position_source_title", sa.String(length=256), nullable=True))
        batch.add_column(sa.Column("position_source_url", sa.String(length=500), nullable=True))
        batch.add_column(sa.Column("position_source_date", sa.Date(), nullable=True))
    with op.batch_alter_table("lng_terminal_operator_terms") as batch:
        batch.add_column(sa.Column("permission_dated_on", sa.Date(), nullable=True))


def downgrade() -> None:
    if op.get_context().as_sql:
        op.get_context().impl.static_output(
            "-- 0003: the downgrade refuses on a live database while a row holds a berth "
            "position or a permission date."
        )
    elif op.get_bind().execute(
        sa.text(
            "SELECT 1 FROM lng_terminal_marine_rules WHERE berth_latitude IS NOT NULL "
            "OR berth_longitude IS NOT NULL OR position_source_title IS NOT NULL "
            "UNION ALL SELECT 1 FROM lng_terminal_operator_terms "
            "WHERE permission_dated_on IS NOT NULL LIMIT 1"
        )
    ).first() is not None:
        raise RuntimeError(
            "a marine-rules row holds a berth position or an operator row holds a permission "
            "date (the firm's records); export them before this downgrade drops the columns."
        )
    with op.batch_alter_table("lng_terminal_operator_terms") as batch:
        batch.drop_column("permission_dated_on")
    with op.batch_alter_table("lng_terminal_marine_rules") as batch:
        for column in (
            "position_source_date",
            "position_source_url",
            "position_source_title",
            "berth_longitude",
            "berth_latitude",
        ):
            batch.drop_column(column)
