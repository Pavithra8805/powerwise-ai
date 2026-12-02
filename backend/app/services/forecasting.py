import calendar
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from statistics import fmean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MeterReading

try:
    import numpy as np
    from sklearn.linear_model import LinearRegression
except ImportError:  # A historical-average forecast remains available without the ML stack.
    np = None
    LinearRegression = None

FORECAST_HISTORY_DAYS = 90
MIN_REGRESSION_READINGS = 14


def calculate_forecast(
    db: Session,
    household_id: int,
    *,
    rate_per_kwh: float,
    fixed_charge: float,
    additional_charges: float,
    today: date | None = None,
) -> dict:
    current_day = today or datetime.now(timezone.utc).date()
    history_start = current_day - timedelta(days=FORECAST_HISTORY_DAYS - 1)
    start = datetime.combine(history_start, time.min, tzinfo=timezone.utc)
    end = datetime.combine(current_day + timedelta(days=1), time.min, tzinfo=timezone.utc)
    readings = db.scalars(
        select(MeterReading).where(
            MeterReading.household_id == household_id,
            MeterReading.timestamp >= start,
            MeterReading.timestamp < end,
        )
    ).all()

    daily_usage: dict[date, float] = defaultdict(float)
    for reading in readings:
        timestamp = reading.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        daily_usage[timestamp.astimezone(timezone.utc).date()] += reading.consumption_kwh

    training = sorted(daily_usage.items())
    if not training:
        raise ValueError("No measured consumption history is available for forecasting.")

    month_start = current_day.replace(day=1)
    month_end = current_day.replace(day=calendar.monthrange(current_day.year, current_day.month)[1])
    previous_month_end = month_start - timedelta(days=1)
    previous_month_start = previous_month_end.replace(day=1)
    current_period_usage = sum(
        value for day, value in training if month_start <= day <= current_day
    )
    previous_month_usage = sum(
        value for day, value in training if previous_month_start <= day <= previous_month_end
    )

    if (
        len(training) >= MIN_REGRESSION_READINGS
        and LinearRegression is not None
        and np is not None
    ):
        first_day = training[0][0]
        x_values = np.asarray([[(day - first_day).days] for day, _ in training], dtype=float)
        y_values = np.asarray([value for _, value in training], dtype=float)
        model = LinearRegression().fit(x_values, y_values)
        forecast_method = "linear_regression"
        prediction_dates = [
            current_day + timedelta(days=offset)
            for offset in range(1, (month_end - current_day).days + 1)
        ]
        if prediction_dates:
            prediction_values = np.maximum(
                model.predict(
                    np.asarray(
                        [[(day - first_day).days] for day in prediction_dates],
                        dtype=float,
                    )
                ),
                0,
            ).tolist()
        else:
            prediction_values = []
    else:
        average_daily_usage = fmean(value for _, value in training)
        forecast_method = "historical_average"
        prediction_dates = [
            current_day + timedelta(days=offset)
            for offset in range(1, (month_end - current_day).days + 1)
        ]
        prediction_values = [average_daily_usage] * len(prediction_dates)

    forecast_additional = sum(prediction_values)
    projected_monthly = round(current_period_usage + forecast_additional, 2)
    estimated_bill = projected_monthly * rate_per_kwh + fixed_charge + additional_charges
    change_percent = (
        None
        if previous_month_usage == 0
        else (projected_monthly - previous_month_usage) / previous_month_usage * 100
    )
    daily = [
        {
            "date": day.isoformat(),
            "actual_consumption_kwh": round(value, 2),
            "forecast_consumption_kwh": None,
        }
        for day, value in training
        if month_start <= day <= current_day
    ]
    daily.extend(
        {
            "date": day.isoformat(),
            "actual_consumption_kwh": None,
            "forecast_consumption_kwh": round(value, 2),
        }
        for day, value in zip(prediction_dates, prediction_values)
    )
    return {
        "household_id": household_id,
        "forecast_method": forecast_method,
        "training_days": len(training),
        "elapsed_days": current_day.day,
        "remaining_days": (month_end - current_day).days,
        "current_period_consumption_kwh": round(current_period_usage, 2),
        "forecast_additional_consumption_kwh": round(forecast_additional, 2),
        "predicted_monthly_consumption_kwh": round(projected_monthly, 2),
        "previous_month_consumption_kwh": round(previous_month_usage, 2),
        "change_percent": None if change_percent is None else round(change_percent, 1),
        "estimated_monthly_bill": round(estimated_bill, 2),
        "rate_per_kwh": rate_per_kwh,
        "fixed_charge": fixed_charge,
        "additional_charges": additional_charges,
        "disclaimer": (
            "Forecasts are estimates based on recorded daily readings and the configured tariff; "
            "actual usage, billing periods, and bills may differ."
        ),
        "daily": daily,
    }
