import datetime as dt

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Every end_date is the first day the row no longer applies. Empty means still true.


class Base(DeclarativeBase):
    pass


class Security(Base):
    __tablename__ = "securities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Ticker(Base):
    __tablename__ = "tickers"
    __table_args__ = (UniqueConstraint("ticker", "start_date"),)

    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id"), primary_key=True
    )
    start_date: Mapped[dt.date] = mapped_column(primary_key=True)
    ticker: Mapped[str]
    end_date: Mapped[dt.date | None]


class IndexMember(Base):
    __tablename__ = "index_members"

    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id"), primary_key=True
    )
    start_date: Mapped[dt.date] = mapped_column(primary_key=True)
    end_date: Mapped[dt.date | None]


class SecNumber(Base):
    """The SEC's number (CIK) for the company behind a security, for its financials.

    Share classes have the same number. A new parent company means a new number."""

    __tablename__ = "sec_numbers"

    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id"), primary_key=True
    )
    cik: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    end_date: Mapped[dt.date | None]


class DailyPrice(Base):
    """Prices as traded that day, not adjusted for splits or dividends."""

    __tablename__ = "daily_prices"
    __table_args__ = (
        CheckConstraint("least(open, high, low, close) > 0", name="prices_positive"),
        CheckConstraint("volume >= 0", name="volume_not_negative"),
    )

    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id"), primary_key=True
    )
    date: Mapped[dt.date] = mapped_column(primary_key=True)
    open: Mapped[float]
    high: Mapped[float]
    low: Mapped[float]
    close: Mapped[float]
    volume: Mapped[int] = mapped_column(BigInteger)


class CorporateAction(Base):
    """A split has a ratio. A dividend has cash. A spin-off has both: `ratio` new
    shares of `other_ticker`, worth `cash` per old share at their first open."""

    __tablename__ = "corporate_actions"

    id: Mapped[str] = mapped_column(primary_key=True)  # Alpaca's ID
    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id"), primary_key=True
    )
    type: Mapped[str]
    ex_date: Mapped[dt.date]
    ratio: Mapped[float | None]
    cash: Mapped[float | None]
    other_ticker: Mapped[str | None]
