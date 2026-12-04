"""A trade's decision link and look-alikes kept as different trades (ADR Decision 44, slice 3).

- ``captured_deals``: the decision behind a trade, which the ETRM does not hold:
  ``decision_kind`` (``opportunity`` or ``hedge_band``), ``decision_ref`` (the opportunity's id
  or the hedge band's contract id), ``decision_linked_by`` and ``decision_linked_at_utc``; and
  ``kept_beside`` (JSON, the deal keys of look-alike trades a trader said are different trades,
  so the Trades page stops showing them as the same trade twice). Every existing row has no
  decision and nothing kept beside it.

Expand-only; the downgrade drops the five columns. Chained after ``0104_phone_trade_ticket``.
"""

import sqlalchemy as sa

from alembic import op

revision = "0105_trade_assignment"
down_revision = "0104_phone_trade_ticket"
branch_labels = None
depends_on = None
# Reversibility, printed by the gated upgrade (scripts/ops/upgrade_database.py).
reversibility = "reversible"
reversibility_note = (
    "The downgrade drops each trade's link to the decision behind it and the record of "
    "look-alike trades kept as different trades; the trades, their trader, book, booking state "
    "and tickets, and the audit trail (which keeps every link and every keep-both) are untouched."
)


def upgrade() -> None:
    with op.batch_alter_table("captured_deals") as batch:
        batch.add_column(sa.Column("decision_kind", sa.String(16), nullable=True))
        batch.add_column(sa.Column("decision_ref", sa.String(128), nullable=True))
        batch.add_column(sa.Column("decision_linked_by", sa.String(128), nullable=True))
        batch.add_column(sa.Column("decision_linked_at_utc", sa.DateTime(timezone=True),
                                   nullable=True))
        batch.add_column(sa.Column("kept_beside", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("captured_deals") as batch:
        batch.drop_column("kept_beside")
        batch.drop_column("decision_linked_at_utc")
        batch.drop_column("decision_linked_by")
        batch.drop_column("decision_ref")
        batch.drop_column("decision_kind")
