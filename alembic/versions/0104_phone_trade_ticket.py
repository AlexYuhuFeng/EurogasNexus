"""A phone trade recorded once, and its pre-filled ETRM ticket (ADR Decision 44, slice 2).

- ``captured_deals``: ``call_reference`` (a phone trade's call reference, free text), and the
  last ETRM ticket made for the trade through the export contract ``etrm.ticket.v1``:
  ``ticket_id``, ``ticket_made_at_utc``, ``ticket_made_by``, ``ticket_file_name`` and
  ``tickets_made`` (how many were made; more than one only when a ticket was made again). Every
  existing row has no call reference and no ticket (``tickets_made`` 0). ``booking_state`` is
  unchanged: a ticket made is not a booking.

Expand-only; the downgrade drops the six columns. Chained after ``0103_trade_booking_state``.
"""

import sqlalchemy as sa

from alembic import op

revision = "0104_phone_trade_ticket"
down_revision = "0103_trade_booking_state"
branch_labels = None
depends_on = None
# Reversibility, printed by the gated upgrade (scripts/ops/upgrade_database.py).
reversibility = "reversible"
reversibility_note = (
    "The downgrade drops each trade's call reference and the record of the ETRM tickets made "
    "for it; the trades, their booking state and the audit trail (which keeps every ticket "
    "made, by whom, the file's name and digest) are untouched."
)


def upgrade() -> None:
    with op.batch_alter_table("captured_deals") as batch:
        batch.add_column(sa.Column("call_reference", sa.String(200), nullable=True))
        batch.add_column(sa.Column("ticket_id", sa.String(32), nullable=True))
        batch.add_column(sa.Column("ticket_made_at_utc", sa.DateTime(timezone=True),
                                   nullable=True))
        batch.add_column(sa.Column("ticket_made_by", sa.String(128), nullable=True))
        batch.add_column(sa.Column("ticket_file_name", sa.String(256), nullable=True))
        batch.add_column(sa.Column("tickets_made", sa.Integer(), nullable=False,
                                   server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("captured_deals") as batch:
        batch.drop_column("tickets_made")
        batch.drop_column("ticket_file_name")
        batch.drop_column("ticket_made_by")
        batch.drop_column("ticket_made_at_utc")
        batch.drop_column("ticket_id")
        batch.drop_column("call_reference")
