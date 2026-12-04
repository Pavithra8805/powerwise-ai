import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.api.routes as auth_routes
from app.api.routes import router
from app.core.database import Base, get_db
from app.models import AuthActionToken, Household, MeterReading, User, UserCredential, UserEmailStatus
from app.services.authentication import hash_password, hash_session_token

TEST_PASSWORD = "correct horse battery staple"


def _mock_email_delivery(monkeypatch, sent_messages: list[tuple[str, str, str]]) -> None:
    monkeypatch.setattr(auth_routes, "email_delivery_configured", lambda: True)
    monkeypatch.setattr(
        auth_routes,
        "send_auth_email",
        lambda recipient, subject, body: sent_messages.append((recipient, subject, body)),
    )


def _email_token(sent_messages: list[tuple[str, str, str]], index: int = -1) -> str:
    body = sent_messages[index][2]
    return body.strip().splitlines()[-1].split("token=", 1)[1]


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    with Session(test_engine) as db:
        user = User(name="API test", email="api-test@example.com")
        db.add(user)
        db.flush()
        household = Household(user_id=user.id, household_name="API test household")
        db.add(household)
        db.add(
            UserCredential(
                user_id=user.id,
                password_hash=hash_password(TEST_PASSWORD),
            )
        )
        db.add(UserEmailStatus(user_id=user.id, verified_at=datetime.now(timezone.utc)))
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
    test_app.state.test_engine = test_engine
    test_app.dependency_overrides[get_db] = override_get_db
    with TestClient(test_app) as test_client:
        login = test_client.post(
            "/api/auth/login",
            json={"email": "api-test@example.com", "password": TEST_PASSWORD},
        )
        assert login.status_code == 200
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


def test_private_endpoints_require_a_valid_session(client: TestClient):
    client.cookies.clear()

    overview = client.get("/api/analytics/overview")
    readings = client.get("/api/readings")
    create = client.post(
        "/api/readings",
        json={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "consumption_kwh": 3,
        },
    )

    assert overview.status_code == 401
    assert readings.status_code == 401
    assert create.status_code == 401


def test_all_household_analytics_and_billing_routes_require_a_session(client: TestClient):
    client.cookies.clear()
    requests = [
        ("GET", "/api/analytics/consumption", {}),
        ("GET", "/api/anomalies", {}),
        ("POST", "/api/anomalies/detect", {}),
        ("GET", "/api/recommendations", {}),
        ("GET", "/api/reports/energy.csv", {}),
        ("GET", "/api/tariff", {}),
        ("PUT", "/api/tariff", {"json": {"rate_per_kwh": 0.25}}),
        ("POST", "/api/forecast", {"json": {}}),
        (
            "POST",
            "/api/simulator/calculate",
            {
                "json": {
                    "days_per_month": 30,
                    "appliances": [
                        {
                            "name": "Lamp",
                            "power_rating_watts": 100,
                            "quantity": 1,
                            "current_hours_per_day": 4,
                            "simulated_hours_per_day": 2,
                        }
                    ],
                }
            },
        ),
    ]

    for method, path, kwargs in requests:
        response = client.request(method, path, **kwargs)
        assert response.status_code == 401, f"{method} {path}: {response.text}"

    preview = client.post(
        "/api/readings/upload/preview",
        files={
            "file": (
                "readings.csv",
                b"timestamp,consumption_kwh\n2026-01-02T12:00:00Z,8.0\n",
                "text/csv",
            )
        },
    )
    assert preview.status_code == 401


def test_registration_requires_email_verification_before_sign_in(
    client: TestClient,
    monkeypatch,
):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    response = client.post(
        "/api/auth/register",
        json={
            "name": "  New User  ",
            "email": "NEW.USER@example.com",
            "password": "correct horse battery",
            "household_name": "  New Home  ",
        },
    )

    assert response.status_code == 202
    assert response.json() == {
        "status": "if_account_needs_verification_email_was_sent"
    }
    assert response.headers.get("set-cookie") is None
    assert len(sent_messages) == 1
    assert sent_messages[0][0] == "new.user@example.com"
    token = _email_token(sent_messages)

    with Session(client.app.state.test_engine) as db:
        token_record = db.get(AuthActionToken, hash_session_token(token))
        assert token_record is not None
        assert token_record.purpose == "verify_email"

    unverified_login = client.post(
        "/api/auth/login",
        json={"email": "new.user@example.com", "password": "correct horse battery"},
    )
    assert unverified_login.status_code == 403

    verified = client.post("/api/auth/verify-email", json={"token": token})
    replayed = client.post("/api/auth/verify-email", json={"token": token})
    login = client.post(
        "/api/auth/login",
        json={"email": "new.user@example.com", "password": "correct horse battery"},
    )
    current_user = client.get("/api/auth/me")
    overview = client.get("/api/analytics/overview")

    assert verified.status_code == 200
    assert replayed.status_code == 400
    assert login.status_code == 200
    assert login.json()["name"] == "New User"
    assert login.json()["email"] == "new.user@example.com"
    assert login.json()["household_id"] == 2
    assert login.json()["household_name"] == "New Home"
    assert "password" not in login.json()
    cookie = login.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=1209600" in cookie
    assert "correct horse battery" not in cookie
    assert current_user.status_code == 200
    assert current_user.json()["id"] == login.json()["id"]
    assert overview.status_code == 200
    assert overview.json()["household_id"] == 2
    assert overview.json()["reading_count"] == 0


def test_registration_uses_generic_response_for_duplicate_email(
    client: TestClient,
    monkeypatch,
):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "New User",
            "email": "new.user@example.com",
            "password": "correct horse battery",
            "household_name": "New Home",
        },
    )

    duplicate = client.post(
        "/api/auth/register",
        json={
            "name": "Another Name",
            "email": "NEW.USER@example.com",
            "password": "another secure password",
            "household_name": "Another Home",
        },
    )

    assert registration.status_code == duplicate.status_code == 202
    assert registration.json() == duplicate.json()
    assert len(sent_messages) == 1


def test_login_rejects_invalid_credentials_and_short_passwords(
    client: TestClient,
    monkeypatch,
):
    invalid_credentials = client.post(
        "/api/auth/login",
        json={"email": "api-test@example.com", "password": "incorrect"},
    )
    short_password = client.post(
        "/api/auth/register",
        json={
            "name": "Short Password",
            "email": "short@example.com",
            "password": "too-short",
            "household_name": "New Home",
        },
    )

    _mock_email_delivery(monkeypatch, [])
    assert invalid_credentials.status_code == 401
    assert invalid_credentials.json()["detail"] == "Email or password is incorrect."
    assert short_password.status_code == 422


def test_registration_fails_before_creating_account_when_smtp_is_unconfigured(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(auth_routes, "email_delivery_configured", lambda: False)
    payload = {
        "name": "New User",
        "email": "smtp-required@example.com",
        "password": "correct horse battery",
        "household_name": "New Home",
    }

    unavailable = client.post("/api/auth/register", json=payload)

    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    retry = client.post("/api/auth/register", json=payload)

    assert unavailable.status_code == 503
    assert retry.status_code == 202
    assert len(sent_messages) == 1


def test_resending_verification_replaces_the_old_token_and_hides_unknown_accounts(
    client: TestClient,
    monkeypatch,
):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "New User",
            "email": "new@example.com",
            "password": "correct horse battery",
            "household_name": "New Home",
        },
    )
    old_token = _email_token(sent_messages)

    resend = client.post(
        "/api/auth/resend-verification",
        json={"email": "new@example.com"},
    )
    unknown = client.post(
        "/api/auth/resend-verification",
        json={"email": "unknown@example.com"},
    )
    new_token = _email_token(sent_messages)
    old_link = client.post("/api/auth/verify-email", json={"token": old_token})
    new_link = client.post("/api/auth/verify-email", json={"token": new_token})

    assert registration.status_code == 202
    assert resend.status_code == unknown.status_code == 202
    assert resend.json() == unknown.json()
    assert len(sent_messages) == 2
    assert old_link.status_code == 400
    assert new_link.status_code == 200


def test_registration_rate_limit_is_enforced(client: TestClient, monkeypatch):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    monkeypatch.setattr(auth_routes, "REGISTER_LIMIT", 1)
    payload = {
        "name": "New User",
        "email": "new@example.com",
        "password": "correct horse battery",
        "household_name": "New Home",
    }

    first = client.post("/api/auth/register", json=payload)
    limited = client.post(
        "/api/auth/register",
        json={**payload, "email": "another@example.com"},
    )

    assert first.status_code == 202
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_verification_resend_and_password_reset_limits_are_enforced(
    client: TestClient,
    monkeypatch,
):
    _mock_email_delivery(monkeypatch, [])
    monkeypatch.setattr(auth_routes, "EMAIL_ACTION_LIMIT", 1)

    resend_first = client.post(
        "/api/auth/resend-verification",
        json={"email": "unknown@example.com"},
    )
    resend_limited = client.post(
        "/api/auth/resend-verification",
        json={"email": "unknown@example.com"},
    )
    reset_first = client.post(
        "/api/auth/password-reset/request",
        json={"email": "unknown@example.com"},
    )
    reset_limited = client.post(
        "/api/auth/password-reset/request",
        json={"email": "unknown@example.com"},
    )

    assert resend_first.status_code == reset_first.status_code == 202
    assert resend_limited.status_code == reset_limited.status_code == 429


def test_password_reset_is_generic_one_time_and_revokes_sessions(
    client: TestClient,
    monkeypatch,
):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)

    existing = client.post(
        "/api/auth/password-reset/request",
        json={"email": "api-test@example.com"},
    )
    unknown = client.post(
        "/api/auth/password-reset/request",
        json={"email": "unknown@example.com"},
    )
    token = _email_token(sent_messages)
    reset = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "password": "a new secure password"},
    )
    replay = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "password": "another secure password"},
    )
    revoked_session = client.get("/api/auth/me")
    old_password = client.post(
        "/api/auth/login",
        json={"email": "api-test@example.com", "password": TEST_PASSWORD},
    )
    new_password = client.post(
        "/api/auth/login",
        json={"email": "api-test@example.com", "password": "a new secure password"},
    )

    assert existing.status_code == unknown.status_code == 202
    assert existing.json() == unknown.json()
    assert len(sent_messages) == 1
    assert reset.status_code == 200
    assert replay.status_code == 400
    assert revoked_session.status_code == 401
    assert old_password.status_code == 401
    assert new_password.status_code == 200


def test_expired_password_reset_token_is_rejected(client: TestClient):
    token = "expired-reset-token-for-test-only-000000000000"
    token_hash = hash_session_token(token)
    with Session(client.app.state.test_engine) as db:
        db.add(
            AuthActionToken(
                token_hash=token_hash,
                user_id=1,
                purpose="password_reset",
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            )
        )
        db.commit()

    response = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "password": "a new secure password"},
    )

    assert response.status_code == 400


def test_expired_verification_token_is_rejected(client: TestClient):
    token = "expired-verification-token-for-test-only-000000"
    with Session(client.app.state.test_engine) as db:
        db.add(
            AuthActionToken(
                token_hash=hash_session_token(token),
                user_id=1,
                purpose="verify_email",
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            )
        )
        db.commit()

    response = client.post("/api/auth/verify-email", json={"token": token})

    assert response.status_code == 400


def test_login_rate_limit_returns_retry_after(client: TestClient, monkeypatch):
    monkeypatch.setattr(auth_routes, "LOGIN_LIMIT", 2)

    first = client.post(
        "/api/auth/login",
        json={"email": "api-test@example.com", "password": "incorrect"},
    )
    limited = client.post(
        "/api/auth/login",
        json={"email": "api-test@example.com", "password": "incorrect"},
    )

    assert first.status_code == 401
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_logout_revokes_the_server_session(client: TestClient):
    response = client.post("/api/auth/logout")

    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_users_cannot_read_or_import_another_households_data(
    client: TestClient,
    monkeypatch,
):
    sent_messages: list[tuple[str, str, str]] = []
    _mock_email_delivery(monkeypatch, sent_messages)
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Second User",
            "email": "second@example.com",
            "password": "correct horse battery",
            "household_name": "Second Home",
        },
    )
    assert registration.status_code == 202
    verified = client.post(
        "/api/auth/verify-email",
        json={"token": _email_token(sent_messages)},
    )
    assert verified.status_code == 200
    client.post("/api/auth/logout")
    login = client.post(
        "/api/auth/login",
        json={"email": "second@example.com", "password": "correct horse battery"},
    )
    foreign_overview = client.get("/api/analytics/overview?household_id=1")
    foreign_reading = client.post(
        "/api/readings",
        json={
            "household_id": 1,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "consumption_kwh": 3,
        },
    )
    foreign_import = client.post(
        "/api/readings/upload/preview",
        files={
            "file": (
                "readings.csv",
                b"timestamp,household_id,consumption_kwh\n"
                b"2026-01-02T12:00:00Z,1,8.0\n",
                "text/csv",
            )
        },
    )

    assert login.status_code == 200
    assert foreign_overview.status_code == 404
    assert foreign_reading.status_code == 404
    assert foreign_import.status_code == 200
    assert foreign_import.json()["valid_count"] == 0
    assert "not available" in foreign_import.json()["invalid_rows"][0]["reason"]


def test_mutations_reject_untrusted_browser_origins(client: TestClient):
    response = client.post(
        "/api/auth/logout",
        headers={"Origin": "https://attacker.example"},
    )

    assert response.status_code == 403
