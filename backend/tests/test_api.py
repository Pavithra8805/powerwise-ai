from datetime import datetime, timedelta, timezone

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
