"""Trades provisional until the ETRM books them (ADR Decision 44, trade capture slice 1).

- ``captured_deals``: ``booking_state`` (``provisional``, the default for every trade, or
  ``booked``), ``etrm_booking_id`` (the ETRM's deal number that booked it) and
  ``booked_at_utc`` (when the ETRM booked it, or when Nexus first read that booking). Every
  existing row becomes ``provisional``: nothing was matched with a stored booking before.
- ``etrm_bookings``: every booking read from the ETRM through ``etrm.bookings.v1`` (one row per
  system and ETRM deal number), with the references that match it to a trade, its economic
  fields in the ETRM's own units, and when it was first read, last changed and last read. A
  cancelled booking keeps its row (``status`` ``cancelled``).

Expand-only; the downgrade drops the table and the three columns. Chained after
``0102_publisher_consents``.
"""

import sqlalchemy as sa

from alembic import op

revision = "0103_trade_booking_state"
down_revision = "0102_publisher_consents"
branch_labels = None
depends_on = None
# Reversibility, printed by the gated upgrade (scripts/ops/upgrade_database.py).
reversibility = "reversible"
reversibility_note = (
    "The downgrade drops the stored ETRM bookings (read the ETRM's export again after a "
    "re-upgrade to restore them) and each trade's booking state; the trades themselves and "
    "every close are untouched, and the audit trail keeps each read and each booking taken."
)


def upgrade() -> None:
    with op.batch_alter_table("captured_deals") as batch:
        batch.add_column(sa.Column("booking_state", sa.String(16), nullable=False,
                                   server_default="provisional"))
        batch.add_column(sa.Column("etrm_booking_id", sa.String(64), nullable=True))
        batch.add_column(sa.Column("booked_at_utc", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "etrm_bookings",
        sa.Column("booking_key", sa.String(96), primary_key=True),
        sa.Column("system", sa.String(16), nullable=False),
        sa.Column("booking_id", sa.String(64), nullable=False),
        sa.Column("book_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("trade_time_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trader", sa.String(128), nullable=False, server_default=""),
        sa.Column("counterparty", sa.String(160), nullable=False, server_default=""),
        sa.Column("venue", sa.String(32), nullable=False, server_default=""),
        sa.Column("venue_reference", sa.String(128), nullable=True),
        sa.Column("external_reference", sa.String(200), nullable=True),
        sa.Column("hub", sa.String(16), nullable=False),
        sa.Column("product", sa.String(32), nullable=False),
        sa.Column("delivery_start", sa.Date(), nullable=False),
        sa.Column("delivery_end", sa.Date(), nullable=False),
        sa.Column("side", sa.String(4), nullable=False),
        sa.Column("volume", sa.Numeric(20, 6), nullable=False),
        sa.Column("volume_unit", sa.String(16), nullable=False),
        sa.Column("total_mwh", sa.Numeric(20, 6), nullable=False),
        sa.Column("price", sa.Numeric(28, 10), nullable=False),
        sa.Column("price_unit", sa.String(16), nullable=False),
        sa.Column("price_currency", sa.String(3), nullable=False),
        sa.Column("booked_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_digest", sa.String(64), nullable=False),
        sa.Column("file_name", sa.String(256), nullable=False),
        sa.Column("first_read_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_read_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_etrm_bookings_day", "etrm_bookings", ["trade_date"])
    op.create_index("ix_etrm_bookings_external", "etrm_bookings", ["external_reference"])
    op.create_index("ix_etrm_bookings_venue_ref", "etrm_bookings", ["venue_reference"])


def downgrade() -> None:
    op.drop_index("ix_etrm_bookings_venue_ref", table_name="etrm_bookings")
    op.drop_index("ix_etrm_bookings_external", table_name="etrm_bookings")
    op.drop_index("ix_etrm_bookings_day", table_name="etrm_bookings")
    op.drop_table("etrm_bookings")
    with op.batch_alter_table("captured_deals") as batch:
        batch.drop_column("booked_at_utc")
        batch.drop_column("etrm_booking_id")
        batch.drop_column("booking_state")
