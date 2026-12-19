"""The carbon desk's deals and end-of-day marks, as the ETRM holds them (migration 0004).

``carbon_deals`` is the read copy of ``etrm.carbon_deals.v1``: EUA and UKA spot, December
futures, options and auction purchases, one row per system and ETRM trade id; a cancelled deal
keeps its row. ``carbon_marks`` is the read copy of ``etrm.carbon_marks.v1``: the firm's own
end-of-day mark per allowance, contract (spot or December of a year) and day. The ETRM is the
record (AGENTS.md rule 8); nothing here is written back to it. Tonnes are exact decimals.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from eurogas_nexus.db.base import Base


class CarbonDealRecord(Base):
    """One carbon deal as the ETRM holds it (a copy; the ETRM wins on any difference)."""

    __tablename__ = "carbon_deals"
    __table_args__ = (
        Index("ix_carbon_deals_position", "book_id", "allowance", "contract_year"),
        Index("ix_carbon_deals_day", "trade_date"),
    )

    #: ``<system>:<trade_id>``: the row's key on every re-read.
    deal_key: Mapped[str] = mapped_column(String(96), primary_key=True)
    system: Mapped[str] = mapped_column(String(16), nullable=False)
    trade_id: Mapped[str] = mapped_column(String(64), nullable=False)
    book_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # booked | cancelled
    #: ``EUA`` or ``UKA``.
    allowance: Mapped[str] = mapped_column(String(4), nullable=False)
    #: ``spot``, ``future``, ``option`` or ``auction``.
    instrument: Mapped[str] = mapped_column(String(8), nullable=False)
    side: Mapped[str] = mapped_column(String(4), nullable=False)
    #: Tonnes of CO2 (one allowance is one tonne), always positive; the side gives the sign.
    quantity_t: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    #: The deal price (``None`` for an option: its premium is the price paid).
    price: Mapped[Decimal | None] = mapped_column(Numeric(28, 10), nullable=True)
    price_unit: Mapped[str] = mapped_column(String(8), nullable=False)  # EUR/t or GBP/t
    price_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    trade_time_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: Delivery or settlement date (spot, auction) or the contract's expiry (future, option).
    delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    #: The year of the December contract, or of the delivery for spot and auction.
    contract_year: Mapped[int] = mapped_column(Integer, nullable=False)
    strike: Mapped[Decimal | None] = mapped_column(Numeric(28, 10), nullable=True)
    option_type: Mapped[str | None] = mapped_column(String(4), nullable=True)  # call | put
    premium: Mapped[Decimal | None] = mapped_column(Numeric(28, 10), nullable=True)
    venue: Mapped[str] = mapped_column(String(32), nullable=False, default="", server_default="")
    counterparty: Mapped[str] = mapped_column(
        String(160), nullable=False, default="", server_default=""
    )
    booked_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    content_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    first_read_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    changed_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CarbonMarkRecord(Base):
    """The firm's own end-of-day mark of one allowance contract, as the ETRM states it."""

    __tablename__ = "carbon_marks"
    __table_args__ = (Index("ix_carbon_marks_read", "allowance", "contract", "mark_date"),)

    #: ``<system>:<allowance>:<contract>:<mark date>``.
    mark_key: Mapped[str] = mapped_column(String(96), primary_key=True)
    system: Mapped[str] = mapped_column(String(16), nullable=False)
    allowance: Mapped[str] = mapped_column(String(4), nullable=False)
    #: ``spot`` or ``Dec-YY``.
    contract: Mapped[str] = mapped_column(String(8), nullable=False)
    mark_date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(28, 10), nullable=False)
    price_unit: Mapped[str] = mapped_column(String(8), nullable=False)
    #: Where the ETRM says the mark comes from (its own curve name, a settlement, a trader).
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    content_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    first_read_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    changed_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
