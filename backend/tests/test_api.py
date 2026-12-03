import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import router
from app.core.database import Base, get_db
from app.models import Household, MeterReading, User


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    with Session(test_engine) as db:
        user = User(name="API test", email="api-test@example.local")
        db.add(user)
        db.flush()
        household = Household(user_id=user.id, household_name="API test household")
        db.add(household)
        db.flush()
        db.add(
            MeterReading(
                household_id=household.id,
                timestamp=datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
                consumption_kwh=4,
                source="manual",
            )
        )
        db.commit()

    def override_get_db():
        with Session(test_engine) as db:
            yield db

    test_app = FastAPI()
    test_app.include_router(router)
    test_app.dependency_overrides[get_db] = override_get_db
    with TestClient(test_app) as test_client:
        yield test_client
    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


def test_reading_creation_duplicate_conflict_and_overview(client: TestClient):
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = {"household_id": 1, "timestamp": timestamp, "consumption_kwh": 6.5}

    created = client.post("/api/readings", json=payload)
    duplicate = client.post("/api/readings", json=payload)
    overview = client.get("/api/analytics/overview?days=7")

    assert created.status_code == 201
    assert created.json()["source"] == "manual"
    response_timestamp = datetime.fromisoformat(created.json()["timestamp"].replace("Z", "+00:00"))
    assert response_timestamp.utcoffset() == timedelta(0)
    assert duplicate.status_code == 409
    assert overview.status_code == 200
    assert overview.json()["reading_count"] == 1
    assert overview.json()["total_consumption_kwh"] == 6.5


def test_csv_preview_import_skips_invalid_and_duplicate_rows(client: TestClient):
    content = (
        b"timestamp,household_id,consumption_kwh\n"
        b"2026-01-02T12:00:00Z,1,8.0\n"
        b"2026-01-02T12:00:00Z,1,8.0\n"
        b"2026-01-01T12:00:00Z,1,4.0\n"
        b"not-a-date,1,3.0\n"
        b"2026-01-03T12:00:00Z,99,3.0\n"
    )

    preview = client.post(
        "/api/readings/upload/preview",
        files={"file": ("readings.csv", content, "text/csv")},
    )
    imported = client.post(
        "/api/readings/upload",
        files={"file": ("readings.csv", content, "text/csv")},
    )
    readings = client.get("/api/readings")

    assert preview.status_code == 200
    assert preview.json()["valid_count"] == 1
    assert len(preview.json()["invalid_rows"]) == 2
    assert len(preview.json()["duplicate_rows"]) == 2
    assert imported.status_code == 200
    assert imported.json()["imported_count"] == 1
    assert len(readings.json()) == 2
    assert next(item for item in readings.json() if item["source"] == "csv")["consumption_kwh"] == 8.0


def test_anomaly_detection_endpoint_reports_injected_spike(client: TestClient):
    today = date.today()
    spike_date = today - timedelta(days=8)
    for offset in range(30, -1, -1):
        day = today - timedelta(days=offset)
        consumption = 26 if day == spike_date else 9 + offset % 3 / 10
        response = client.post(
            "/api/readings",
            json={
                "household_id": 1,
                "timestamp": datetime.combine(
                    day, datetime.min.time().replace(hour=12), tzinfo=timezone.utc
                ).isoformat(),
                "consumption_kwh": consumption,
            },
        )
        assert response.status_code == 201

    report = client.get("/api/anomalies?days=90")
    detection = client.post("/api/anomalies/detect?days=90")

    assert report.status_code == 200
    assert report.json()["model_used"] == "isolation_forest"
    spike = next(
        item for item in report.json()["anomalies"] if item["date"] == spike_date.isoformat()
    )
    assert spike["actual_consumption_kwh"] == 26
    assert spike["severity"] == "high"
    assert "not proof of a fault" in spike["explanation"]
    assert detection.status_code == 200
    assert detection.json()["model_used"] == "isolation_forest"


def test_tariff_forecast_and_simulator_endpoints(client: TestClient):
    unconfigured = client.get("/api/tariff")
    blocked_forecast = client.post("/api/forecast", json={"household_id": 1})
    blocked_simulation = client.post(
        "/api/simulator/calculate",
        json={
            "household_id": 1,
            "days_per_month": 30,
            "appliances": [
                {
                    "name": "Example appliance",
                    "power_rating_watts": 1000,
                    "quantity": 1,
                    "current_hours_per_day": 4,
                    "simulated_hours_per_day": 2,
                }
            ],
        },
    )
    assert unconfigured.status_code == 200
    assert unconfigured.json()["configured"] is False
    assert blocked_forecast.status_code == 409
    assert blocked_simulation.status_code == 409

    tariff = client.put(
        "/api/tariff?household_id=1",
        json={"rate_per_kwh": 0.25, "fixed_charge": 12, "additional_charges": 3},
    )
    assert tariff.status_code == 200
    assert tariff.json()["configured"] is True
    assert tariff.json()["rate_per_kwh"] == 0.25

    today = date.today()
    for offset in range(30, -1, -1):
        day = today - timedelta(days=offset)
        response = client.post(
            "/api/readings",
            json={
                "household_id": 1,
                "timestamp": datetime.combine(
                    day, datetime.min.time().replace(hour=12), tzinfo=timezone.utc
                ).isoformat(),
                "consumption_kwh": 10 + offset / 100,
            },
        )
        assert response.status_code == 201

    forecast = client.post("/api/forecast", json={"household_id": 1})
    simulation = client.post(
        "/api/simulator/calculate",
        json={
            "household_id": 1,
            "days_per_month": 30,
            "appliances": [
                {
                    "name": "Example appliance",
                    "power_rating_watts": 1000,
                    "quantity": 1,
                    "current_hours_per_day": 4,
                    "simulated_hours_per_day": 2,
                }
            ],
        },
    )

    assert forecast.status_code == 200
    assert forecast.json()["estimated_monthly_bill"] == round(
        forecast.json()["predicted_monthly_consumption_kwh"] * 0.25 + 15,
        2,
    )
    assert forecast.json()["forecast_method"] == "linear_regression"
    assert simulation.status_code == 200
    assert simulation.json()["consumption_savings_kwh"] == 60
    assert simulation.json()["estimated_cost_savings"] == 15


def test_recommendations_endpoint_uses_local_rules_and_handles_missing_households(client: TestClient):
    response = client.get("/api/recommendations?days=7")
    missing_household = client.get("/api/recommendations?household_id=99")

    assert response.status_code == 200
    assert response.json()["method"] == "local_rules"
    assert response.json()["recommendations"][0]["category"] == "data_quality"
    assert "computed locally" in response.json()["disclaimer"]
    assert missing_household.status_code == 404


def test_energy_report_download_contains_summary_and_measured_daily_rows(client: TestClient):
    today = datetime.now(timezone.utc).date()
    created = client.post(
        "/api/readings",
        json={
            "household_id": 1,
            "timestamp": datetime.combine(
                today, datetime.min.time().replace(hour=12), tzinfo=timezone.utc
            ).isoformat(),
            "consumption_kwh": 8.5,
        },
    )
    response = client.get("/api/reports/energy.csv?days=7")

    assert created.status_code == 201
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].endswith(
        'filename="powerwise-energy-report-7-days.csv"'
    )
    rows = list(csv.DictReader(StringIO(response.text)))
    summary = next(row for row in rows if row["record_type"] == "summary")
    today_row = next(row for row in rows if row["date"] == today.isoformat())
    missing_day = next(
        row for row in rows if row["date"] != today.isoformat() and row["reading_count"] == "0"
    )

    assert summary["total_consumption_kwh"] == "8.5"
    assert today_row["consumption_kwh"] == "8.5"
    assert today_row["reading_count"] == "1"
    assert missing_day["consumption_kwh"] == ""
    assert missing_day["reading_count"] == "0"
