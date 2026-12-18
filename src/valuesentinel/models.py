"""SQLAlchemy ORM models for ValueSentinel."""

from __future__ import annotations

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""


# ── Enums ──────────────────────────────────────────────


class MetricType(enum.StrEnum):
    PE_TRAILING = "pe_trailing"
    PE_FORWARD = "pe_forward"
    EV_EBITDA = "ev_ebitda"
    EV_EBIT = "ev_ebit"
    P_FCF = "p_fcf"
    P_FFO = "p_ffo"
    P_AFFO = "p_affo"
    P_B = "p_b"
    P_S = "p_s"


METRIC_DISPLAY_NAMES: dict[MetricType, str] = {
    MetricType.PE_TRAILING: "P/E (Trailing)",
    MetricType.PE_FORWARD: "P/E (Forward)",
    MetricType.EV_EBITDA: "EV/EBITDA",
    MetricType.EV_EBIT: "EV/EBIT",
    MetricType.P_FCF: "P/FCF",
    MetricType.P_FFO: "P/FFO",
    MetricType.P_AFFO: "P/AFFO",
    MetricType.P_B: "P/B",
    MetricType.P_S: "P/S",
}


class ConditionType(enum.StrEnum):
    ABSOLUTE_BELOW = "absolute_below"  # metric < X
    ABSOLUTE_ABOVE = "absolute_above"  # metric > X
    PERCENTAGE_DROP = "percentage_drop"  # metric drops Z% from baseline
    PERCENTAGE_RISE = "percentage_rise"  # metric rises Z% from baseline
    HISTORICAL_LOW = "historical_low"  # rolling window low
    HISTORICAL_HIGH = "historical_high"  # rolling window high


class AlertStatus(enum.StrEnum):
    ACTIVE = "active"
    TRIGGERED = "triggered"
    PAUSED = "paused"
    STOPPED = "stopped"
    ACKNOWLEDGED = "acknowledged"


class AlertPriority(enum.StrEnum):
    CRITICAL = "critical"
    NORMAL = "normal"
    INFORMATIONAL = "informational"


class CooldownPeriod(enum.StrEnum):
    ONE_HOUR = "1h"
    SIX_HOURS = "6h"
    TWELVE_HOURS = "12h"
    TWENTY_FOUR_HOURS = "24h"
    FORTY_EIGHT_HOURS = "48h"
    ONE_WEEK = "1w"


COOLDOWN_SECONDS: dict[CooldownPeriod, int] = {
    CooldownPeriod.ONE_HOUR: 3600,
    CooldownPeriod.SIX_HOURS: 21600,
    CooldownPeriod.TWELVE_HOURS: 43200,
    CooldownPeriod.TWENTY_FOUR_HOURS: 86400,
    CooldownPeriod.FORTY_EIGHT_HOURS: 172800,
    CooldownPeriod.ONE_WEEK: 604800,
}


class DeliveryStatus(enum.StrEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


class TickerDataStatus(enum.StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


# ── Models ─────────────────────────────────────────────


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Ticker(Base):
    """A watched ticker symbol."""

    __tablename__ = "tickers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(50), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_reit: Mapped[bool] = mapped_column(Boolean, default=False)
    data_status: Mapped[TickerDataStatus] = mapped_column(
        Enum(TickerDataStatus), default=TickerDataStatus.OK, nullable=False
    )
    last_fundamental_refresh: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    history_years_available: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    fundamentals: Mapped[list[FundamentalData]] = relationship(
        "FundamentalData", back_populates="ticker", cascade="all, delete-orphan"
    )
    alerts: Mapped[list[Alert]] = relationship(
        "Alert", back_populates="ticker", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Ticker {self.symbol}>"


class FundamentalData(Base):
    """Cached quarterly/annual fundamental data for a ticker."""

    __tablename__ = "fundamental_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tickers.id", ondelete="CASCADE"), nullable=False
    )
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_type: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Income Statement
    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    ebitda: Mapped[float | None] = mapped_column(Float, nullable=True)
    ebit: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Per-share
    eps_trailing: Mapped[float | None] = mapped_column(Float, nullable=True)
    eps_forward: Mapped[float | None] = mapped_column(Float, nullable=True)
    book_value_per_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    revenue_per_share: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Balance Sheet
    total_debt: Mapped[float | None] = mapped_column(Float, nullable=True)
    cash_and_equivalents: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_equity: Mapped[float | None] = mapped_column(Float, nullable=True)
    minority_interest: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares_outstanding: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Cash Flow
    free_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)

    # REIT Specifics
    ffo: Mapped[float | None] = mapped_column(Float, nullable=True)
    affo: Mapped[float | None] = mapped_column(Float, nullable=True)
    depreciation_amortization: Mapped[float | None] = mapped_column(Float, nullable=True)
    gains_on_asset_sales: Mapped[float | None] = mapped_column(Float, nullable=True)
    recurring_capex: Mapped[float | None] = mapped_column(Float, nullable=True)

    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    ticker: Mapped[Ticker] = relationship("Ticker", back_populates="fundamentals")

    __table_args__ = (
        UniqueConstraint("ticker_id", "period_end", "period_type", name="uq_fundamental_period"),
    )

    def __repr__(self) -> str:
        return f"<FundamentalData ticker_id={self.ticker_id} period={self.period_end}>"


class Alert(Base):
    """An alert definition created by the user."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tickers.id", ondelete="CASCADE"), nullable=False
    )
    metric: Mapped[MetricType] = mapped_column(Enum(MetricType), nullable=False)
    condition: Mapped[ConditionType] = mapped_column(Enum(ConditionType), nullable=False)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    priority: Mapped[AlertPriority] = mapped_column(
        Enum(AlertPriority), default=AlertPriority.NORMAL, nullable=False
    )
    cooldown: Mapped[CooldownPeriod] = mapped_column(
        Enum(CooldownPeriod), default=CooldownPeriod.TWENTY_FOUR_HOURS, nullable=False
    )
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus), default=AlertStatus.ACTIVE, nullable=False
    )

    # Notification channels
    notify_email: Mapped[bool] = mapped_column(Boolean, default=False)
    notify_telegram: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_discord: Mapped[bool] = mapped_column(Boolean, default=False)
    notify_pushover: Mapped[bool] = mapped_column(Boolean, default=False)

    # Tracking
    last_triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_triggered_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    trigger_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    ticker: Mapped[Ticker] = relationship("Ticker", back_populates="alerts")
    history: Mapped[list[AlertHistory]] = relationship(
        "AlertHistory", back_populates="alert", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Alert {self.id} ticker_id={self.ticker_id} "
            f"{self.metric.value} {self.condition.value}>"
        )


class AlertHistory(Base):
    """Log of every alert trigger event."""

    __tablename__ = "alert_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False
    )
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    historical_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    historical_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    timeframe_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus), default=DeliveryStatus.PENDING, nullable=False
    )
    delivery_channels: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ev_simplified: Mapped[bool] = mapped_column(Boolean, default=False)

    alert: Mapped[Alert] = relationship("Alert", back_populates="history")

    def __repr__(self) -> str:
        return f"<AlertHistory alert_id={self.alert_id} at {self.triggered_at}>"
