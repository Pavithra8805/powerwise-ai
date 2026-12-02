from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    households: Mapped[list["Household"]] = relationship(back_populates="user")


class Household(Base):
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    household_name: Mapped[str] = mapped_column(String(120), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="Sample location")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="households")
    readings: Mapped[list["MeterReading"]] = relationship(back_populates="household", cascade="all, delete-orphan")


class MeterReading(Base):
    __tablename__ = "meter_readings"
    __table_args__ = (
        CheckConstraint("consumption_kwh >= 0", name="ck_reading_consumption_nonnegative"),
        CheckConstraint("source IN ('demo', 'manual', 'csv')", name="ck_reading_source"),
        UniqueConstraint("household_id", "timestamp", name="uq_reading_household_timestamp"),
        Index("ix_readings_household_timestamp", "household_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumption_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    household: Mapped["Household"] = relationship(back_populates="readings")


class TariffSettings(Base):
    __tablename__ = "tariff_settings"
    __table_args__ = (
        CheckConstraint("rate_per_kwh > 0", name="ck_tariff_rate_positive"),
        CheckConstraint("fixed_charge >= 0", name="ck_tariff_fixed_nonnegative"),
        CheckConstraint("additional_charges >= 0", name="ck_tariff_additional_nonnegative"),
        UniqueConstraint("household_id", name="uq_tariff_household"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), nullable=False)
    rate_per_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    fixed_charge: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    additional_charges: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    household: Mapped["Household"] = relationship()
