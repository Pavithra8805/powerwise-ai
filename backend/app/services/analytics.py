from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Household, MeterReading


def get_household(db: Session, household_id: int) -> Household | None:
    return db.get(Household, household_id)


def get_daily_consumption(
    db: Session,
    household_id: int,
    start_date: date,
    end_date: date,
) -> tuple[list[dict], int]:
    start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
    readings = db.scalars(
        select(MeterReading)
        .where(
            MeterReading.household_id == household_id,
            MeterReading.timestamp >= start,
            MeterReading.timestamp < end,
        )
        .order_by(MeterReading.timestamp)
    ).all()

    totals: dict[date, float] = defaultdict(float)
    for reading in readings:
        timestamp = reading.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        totals[timestamp.astimezone(timezone.utc).date()] += reading.consumption_kwh

    daily = [
        {"date": (start_date + timedelta(days=offset)).isoformat(),
         "consumption_kwh": round(totals[start_date + timedelta(days=offset)], 2)}
        for offset in range((end_date - start_date).days + 1)
    ]
    return daily, len(readings)


def build_overview(db: Session, household_id: int, days: int, end_date: date | None = None) -> dict | None:
    household = get_household(db, household_id)
    if household is None:
        return None

    end = end_date or datetime.now(timezone.utc).date()
    start = end - timedelta(days=days - 1)
    previous_end = start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=days - 1)
    daily, reading_count = get_daily_consumption(db, household_id, start, end)
    previous_daily, previous_reading_count = get_daily_consumption(
        db, household_id, previous_start, previous_end
    )
    total = round(sum(item["consumption_kwh"] for item in daily), 2)
    previous_total = round(sum(item["consumption_kwh"] for item in previous_daily), 2)
    change = None if previous_total == 0 else round((total - previous_total) / previous_total * 100, 1)
    return {
        "household_id": household_id,
        "household_name": household.household_name,
        "days": days,
        "total_consumption_kwh": total,
        "average_daily_kwh": round(total / days, 2),
        "previous_period_kwh": previous_total,
        "change_percent": change,
        "reading_count": reading_count,
        "previous_reading_count": previous_reading_count,
        "demo_data": db.scalar(
            select(MeterReading.id)
            .where(MeterReading.household_id == household_id)
            .where(MeterReading.source == "demo")
            .where(
                MeterReading.timestamp >= datetime.combine(start, time.min, tzinfo=timezone.utc),
                MeterReading.timestamp < datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc),
            )
            .limit(1)
        ) is not None,
        "daily": daily,
    }
