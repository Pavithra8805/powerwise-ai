from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MeterReading
from app.schemas import AnomalyItem

try:
    import numpy as np
    from sklearn.ensemble import IsolationForest
except ImportError:  # Keep the statistical detector available without the optional ML stack.
    np = None
    IsolationForest = None

MIN_MODEL_READINGS = 14
BASELINE_DAYS = 14


def analyze_household(
    db: Session,
    household_id: int,
    days: int,
    *,
    today: date | None = None,
) -> dict:
    end_date = today or datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days - 1)
    start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
    readings = db.scalars(
        select(MeterReading).where(
            MeterReading.household_id == household_id,
            MeterReading.timestamp >= start,
            MeterReading.timestamp < end,
        )
    ).all()
    totals: dict[date, float] = defaultdict(float)
    for reading in readings:
        timestamp = reading.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        totals[timestamp.astimezone(timezone.utc).date()] += reading.consumption_kwh

    method, anomalies = find_anomalies(sorted(totals.items()))
    return {
        "household_id": household_id,
        "lookback_days": days,
        "readings_analyzed": len(totals),
        "model_used": method,
        "anomalies": anomalies,
    }


def find_anomalies(readings: list[tuple[date, float]]) -> tuple[str, list[AnomalyItem]]:
    ordered = sorted(readings, key=lambda item: item[0])
    if len(ordered) >= MIN_MODEL_READINGS and IsolationForest is not None and np is not None:
        model = IsolationForest(random_state=42, contamination="auto", n_estimators=100)
        outlier_flags = model.fit_predict(
            np.asarray([value for _, value in ordered], dtype=float).reshape(-1, 1)
        )
        method = "isolation_forest"
    else:
        outlier_flags = [-1] * len(ordered)
        method = "statistical"

    anomalies = []
    for index, (reading_date, actual) in enumerate(ordered):
        history = [value for _, value in ordered[max(0, index - BASELINE_DAYS):index]]
        if len(history) < 3:
            history = [value for position, (_, value) in enumerate(ordered) if position != index]
        if not history:
            continue

        expected = median(history)
        deviations = [abs(value - expected) for value in history]
        median_absolute_deviation = median(deviations)
        threshold = max(3 * 1.4826 * median_absolute_deviation, expected * 0.4, 0.25)
        difference = actual - expected
        if abs(difference) <= threshold:
            continue
        if method == "isolation_forest" and outlier_flags[index] != -1:
            continue

        deviation_percent = difference / expected * 100 if expected else 0
        relative_change = abs(deviation_percent)
        severity = "high" if relative_change >= 75 else "medium" if relative_change >= 40 else "low"
        direction = "higher" if difference > 0 else "lower"
        anomalies.append(
            AnomalyItem(
                date=reading_date.isoformat(),
                actual_consumption_kwh=round(actual, 2),
                expected_consumption_kwh=round(expected, 2),
                difference_kwh=round(difference, 2),
                deviation_percent=round(deviation_percent, 1),
                severity=severity,
                explanation=(
                    f"Consumption was {relative_change:.1f}% {direction} than the recent "
                    f"{len(history)}-day median. This is an unusual reading, not proof of a fault."
                ),
                suggested_action=(
                    "Review the meter reading and appliances used around this date; "
                    "consider checking for a repeated pattern."
                ),
                detection_method=method,
            )
        )
    return method, anomalies
