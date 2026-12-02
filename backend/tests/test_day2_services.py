from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import Household, MeterReading, User
from app.schemas import ApplianceInput, SimulatorRequest, TariffUpdate
from app.services import anomaly_detection
from app.services.anomaly_detection import find_anomalies
from app.services.forecasting import calculate_forecast
from app.services.simulator import calculate_simulation
from app.services.tariffs import save_tariff


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        user = User(name="Day 2 test", email="day2@example.local")
        session.add(user)
        session.flush()
        household = Household(user_id=user.id, household_name="Day 2 test household")
        session.add(household)
        session.flush()
        yield session, household.id
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_isolation_forest_flags_injected_spike_and_explains_uncertainty():
    readings = [
        (date(2026, 1, 1) + timedelta(days=index), 28.0 if index == 18 else 10.0 + index % 3 / 10)
        for index in range(30)
    ]

    method, anomalies = find_anomalies(readings)

    assert method == "isolation_forest"
    spike = next(item for item in anomalies if item.date == "2026-01-19")
    assert spike.actual_consumption_kwh == 28
    assert spike.severity == "high"
    assert "not proof of a fault" in spike.explanation


def test_short_history_uses_statistical_fallback():
    readings = [
        (date(2026, 1, 1) + timedelta(days=index), 25.0 if index == 7 else 8.0)
        for index in range(10)
    ]

    method, anomalies = find_anomalies(readings)

    assert method == "statistical"
    assert any(item.date == "2026-01-08" for item in anomalies)


def test_statistical_fallback_is_available_when_ml_library_is_unavailable(monkeypatch):
    readings = [
        (date(2026, 1, 1) + timedelta(days=index), 28.0 if index == 18 else 10.0)
        for index in range(30)
    ]
    monkeypatch.setattr(anomaly_detection, "IsolationForest", None)
    monkeypatch.setattr(anomaly_detection, "np", None)

    method, anomalies = find_anomalies(readings)

    assert method == "statistical"
    assert any(item.date == "2026-01-19" for item in anomalies)


def test_simulator_calculates_energy_and_cost_savings():
    request = SimulatorRequest(
        household_id=1,
        days_per_month=30,
        appliances=[
            ApplianceInput(
                name="Example appliance",
                power_rating_watts=1000,
                quantity=1,
                current_hours_per_day=4,
                simulated_hours_per_day=2,
            )
        ],
    )

    result = calculate_simulation(request, rate_per_kwh=0.25)

    assert result["current_consumption_kwh"] == 120
    assert result["simulated_consumption_kwh"] == 60
    assert result["consumption_savings_kwh"] == 60
    assert result["estimated_cost_savings"] == 15


def test_forecast_uses_regression_and_includes_configured_charges(db):
    session, household_id = db
    today = date(2026, 3, 15)
    for offset in range(60, -1, -1):
        day = today - timedelta(days=offset)
        session.add(
            MeterReading(
                household_id=household_id,
                timestamp=datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc),
                consumption_kwh=10 + (60 - offset) * 0.02,
                source="manual",
            )
        )
    session.commit()

    result = calculate_forecast(
        session,
        household_id,
        rate_per_kwh=0.25,
        fixed_charge=12,
        additional_charges=3,
        today=today,
    )

    assert result["forecast_method"] == "linear_regression"
    assert result["training_days"] == 61
    assert result["elapsed_days"] == 15
    assert result["remaining_days"] == 16
    assert result["current_period_consumption_kwh"] > 0
    assert result["estimated_monthly_bill"] == round(
        result["predicted_monthly_consumption_kwh"] * 0.25 + 15,
        2,
    )
    assert result["previous_month_consumption_kwh"] > 0
    assert result["disclaimer"]


def test_forecast_uses_historical_average_with_insufficient_history(db):
    session, household_id = db
    today = date(2026, 3, 2)
    session.add(
        MeterReading(
            household_id=household_id,
            timestamp=datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
            consumption_kwh=10,
            source="manual",
        )
    )
    session.commit()

    result = calculate_forecast(
        session,
        household_id,
        rate_per_kwh=0.5,
        fixed_charge=0,
        additional_charges=0,
        today=today,
    )

    assert result["forecast_method"] == "historical_average"
    assert result["training_days"] == 1
    assert result["predicted_monthly_consumption_kwh"] == 300


def test_forecast_at_month_end_has_no_remaining_day_predictions(db):
    session, household_id = db
    today = date(2026, 3, 31)
    for offset in range(30, -1, -1):
        day = today - timedelta(days=offset)
        session.add(
            MeterReading(
                household_id=household_id,
                timestamp=datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc),
                consumption_kwh=10,
                source="manual",
            )
        )
    session.commit()

    result = calculate_forecast(
        session,
        household_id,
        rate_per_kwh=0.25,
        fixed_charge=12,
        additional_charges=3,
        today=today,
    )

    assert result["remaining_days"] == 0
    assert result["forecast_additional_consumption_kwh"] == 0
    assert result["predicted_monthly_consumption_kwh"] == 310
    assert result["estimated_monthly_bill"] == 92.5


def test_tariff_settings_can_be_created_and_updated(db):
    session, household_id = db

    first = save_tariff(
        session,
        household_id,
        TariffUpdate(rate_per_kwh=0.2, fixed_charge=5, additional_charges=2),
    )
    second = save_tariff(
        session,
        household_id,
        TariffUpdate(rate_per_kwh=0.3, fixed_charge=4, additional_charges=1),
    )

    assert first.id == second.id
    assert second.rate_per_kwh == pytest.approx(0.3)
    assert second.fixed_charge == pytest.approx(4)
    assert second.additional_charges == pytest.approx(1)
