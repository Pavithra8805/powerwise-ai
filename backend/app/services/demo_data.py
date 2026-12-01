import math
import random
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Household, MeterReading, User


def generate_demo_readings(
    *,
    days: int = 90,
    today: datetime | None = None,
    seed: int = 2025,
) -> list[dict]:
    rng = random.Random(seed)
    end_date = (today or datetime.now(timezone.utc)).date()
    readings = []

    for offset in range(days - 1, -1, -1):
        day = end_date - timedelta(days=offset)
        weekend_adjustment = 0.8 if day.weekday() >= 5 else 0
        seasonal_variation = 0.5 * math.sin(offset / 11)
        consumption = max(4.0, 10.2 + weekend_adjustment + seasonal_variation + rng.uniform(-1.3, 1.3))
        if offset in (17, 61):
            consumption += 9.5
        elif offset == 43:
            consumption += 6.0
        readings.append(
            {
                "timestamp": datetime.combine(day, time(hour=12), tzinfo=timezone.utc),
                "consumption_kwh": round(consumption, 2),
            }
        )
    return readings


def ensure_demo_data(db: Session) -> None:
    user = db.scalar(select(User).where(User.email == "demo@powerwise.local"))
    if user is None:
        user = User(name="Demo User", email="demo@powerwise.local")
        db.add(user)
        db.flush()

    household = db.scalar(select(Household).where(Household.user_id == user.id))
    if household is None:
        household = Household(user_id=user.id, household_name="Demo household", location="Sample location")
        db.add(household)
        db.flush()

    has_readings = db.scalar(
        select(MeterReading.id).where(MeterReading.household_id == household.id).limit(1)
    )
    if has_readings is None:
        db.add_all(
            MeterReading(household_id=household.id, source="demo", **reading)
            for reading in generate_demo_readings()
        )
    db.commit()
