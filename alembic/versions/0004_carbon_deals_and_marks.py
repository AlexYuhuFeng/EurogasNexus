"""The carbon desk's deals and end-of-day marks, read from the ETRM.

Adds two tables, ``carbon_deals`` (``etrm.carbon_deals.v1``: EUA and UKA spot, December futures,
options and auction purchases) and ``carbon_marks`` (``etrm.carbon_marks.v1``: the firm's own
end-of-day mark per allowance contract). Purely additive: no existing table or column changes,
and no row is written. The ETRM stays the record; both tables are read copies.

The downgrade drops both tables and refuses while either holds a row (they are the firm's
position and mark history as imported; re-importing the files restores them).
"""

import sqlalchemy as sa

from alembic import op

revision = "0004_carbon_deals_and_marks"
down_revision = "0003_marine_rules_berth_position"
branch_labels = None
depends_on = None
reversibility = "conditional"
reversibility_note = (
    "The downgrade drops carbon_deals and carbon_marks; it refuses while either holds a row. "
    "Both are copies of ETRM files: export them, or import the files again after the upgrade."
)


def upgrade() -> None:
    op.create_table(
        "carbon_deals",
        sa.Column("deal_key", sa.String(length=96), nullable=False),
        sa.Column("system", sa.String(length=16), nullable=False),
        sa.Column("trade_id", sa.String(length=64), nullable=False),
        sa.Column("book_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("allowance", sa.String(length=4), nullable=False),
        sa.Column("instrument", sa.String(length=8), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column("quantity_t", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("price", sa.Numeric(precision=28, scale=10), nullable=True),
        sa.Column("price_unit", sa.String(length=8), nullable=False),
        sa.Column("price_currency", sa.String(length=3), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("trade_time_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_date", sa.Date(), nullable=False),
        sa.Column("contract_year", sa.Integer(), nullable=False),
        sa.Column("strike", sa.Numeric(precision=28, scale=10), nullable=True),
        sa.Column("option_type", sa.String(length=4), nullable=True),
        sa.Column("premium", sa.Numeric(precision=28, scale=10), nullable=True),
        sa.Column("venue", sa.String(length=32), server_default="", nullable=False),
        sa.Column("counterparty", sa.String(length=160), server_default="", nullable=False),
        sa.Column("booked_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_digest", sa.String(length=64), nullable=False),
        sa.Column("file_name", sa.String(length=256), nullable=False),
        sa.Column("first_read_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("deal_key"),
    )
    op.create_index(
        "ix_carbon_deals_position",
        "carbon_deals",
        ["book_id", "allowance", "contract_year"],
        unique=False,
    )
    op.create_index("ix_carbon_deals_day", "carbon_deals", ["trade_date"], unique=False)
    op.create_table(
        "carbon_marks",
        sa.Column("mark_key", sa.String(length=96), nullable=False),
        sa.Column("system", sa.String(length=16), nullable=False),
        sa.Column("allowance", sa.String(length=4), nullable=False),
        sa.Column("contract", sa.String(length=8), nullable=False),
        sa.Column("mark_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(precision=28, scale=10), nullable=False),
        sa.Column("price_unit", sa.String(length=8), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("content_digest", sa.String(length=64), nullable=False),
        sa.Column("file_name", sa.String(length=256), nullable=False),
        sa.Column("first_read_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("mark_key"),
    )
    op.create_index(
        "ix_carbon_marks_read", "carbon_marks", ["allowance", "contract", "mark_date"],
        unique=False,
    )


def downgrade() -> None:
    if op.get_context().as_sql:
        op.get_context().impl.static_output(
            "-- 0004: the downgrade refuses on a live database while either table holds a row."
        )
    else:
        bind = op.get_bind()
        for table in ("carbon_deals", "carbon_marks"):
            if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first() is not None:
                raise RuntimeError(
                    f"{table} holds rows (a copy of the ETRM's carbon files); export them or "
                    "import the files again after the upgrade, then repeat this downgrade."
                )
    op.drop_index("ix_carbon_marks_read", table_name="carbon_marks")
    op.drop_table("carbon_marks")
    op.drop_index("ix_carbon_deals_day", table_name="carbon_deals")
    op.drop_index("ix_carbon_deals_position", table_name="carbon_deals")
    op.drop_table("carbon_deals")
