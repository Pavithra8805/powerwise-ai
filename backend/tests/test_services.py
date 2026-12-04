from datetime import date, datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import Household, MeterReading, User, UserCredential, UserEmailStatus
from app.services.analytics import build_overview
from app.services.authentication import ensure_legacy_email_statuses
from app.services.demo_data import generate_demo_readings
from app.services.csv_import import parse_csv


def test_demo_data_has_90_deterministic_daily_readings_and_spikes():
    first = generate_demo_readings(days=90, today=datetime(2026, 1, 1, tzinfo=timezone.utc))
    second = generate_demo_readings(days=90, today=datetime(2026, 1, 1, tzinfo=timezone.utc))

    assert len(first) == 90
    assert first == second
    values = [reading["consumption_kwh"] for reading in first]
    assert max(values) > 18
    assert all(value > 0 for value in values)


def test_csv_parser_validates_values_and_file_duplicates():
    content = (
        b"timestamp,household_id,consumption_kwh\n"
        b"2026-01-01T12:00:00Z,1,7.25\n"
        b"2026-01-01T12:00:00Z,1,7.25\n"
        b"not-a-date,1,3\n"
        b"2026-01-02T12:00:00Z,1,-1\n"
    )

    result = parse_csv(content)

    assert len(result["valid_rows"]) == 1
    assert result["valid_rows"][0].timestamp.date() == date(2026, 1, 1)
    assert len(result["duplicate_rows"]) == 1
    assert len(result["invalid_rows"]) == 2


def test_csv_parser_reports_missing_columns():
    try:
        parse_csv(b"timestamp,consumption_kwh\n2026-01-01T12:00:00Z,3\n")
    except ValueError as error:
        assert "household_id" in str(error)
    else:
        raise AssertionError("Missing required column should fail")


def test_csv_parser_uses_the_authenticated_household_when_id_is_omitted():
    result = parse_csv(
        b"timestamp,consumption_kwh\n2026-01-01T12:00:00Z,3\n",
        default_household_id=42,
    )

    assert len(result["valid_rows"]) == 1
    assert result["valid_rows"][0].household_id == 42


def test_overview_aggregates_daily_usage_and_compares_previous_period():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        user = User(name="Test user", email="test@example.local")
        db.add(user)
        db.flush()
        household = Household(user_id=user.id, household_name="Test household")
        db.add(household)
        db.flush()
        db.add_all(
            [
                MeterReading(
                    household_id=household.id,
                    timestamp=datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
                    consumption_kwh=4,
                    source="manual",
                ),
                MeterReading(
                    household_id=household.id,
                    timestamp=datetime(2026, 1, 8, 12, tzinfo=timezone.utc),
                    consumption_kwh=6,
                    source="manual",
                ),
            ]
        )
        db.commit()

        overview = build_overview(db, household.id, 7, end_date=date(2026, 1, 14))

        assert overview is not None
        assert overview["total_consumption_kwh"] == 6
        assert overview["previous_period_kwh"] == 4
        assert overview["change_percent"] == 50
        assert overview["reading_count"] == 1
        assert overview["daily"][0] == {"date": "2026-01-08", "consumption_kwh": 6}

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_legacy_accounts_are_grandfathered_without_verifying_new_accounts():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        legacy_user = User(name="Legacy user", email="legacy@example.com")
        new_user = User(name="New user", email="new@example.com")
        db.add_all([legacy_user, new_user])
        db.flush()
        db.add_all(
            [
                UserCredential(user_id=legacy_user.id, password_hash="legacy-hash"),
                UserCredential(user_id=new_user.id, password_hash="new-hash"),
                UserEmailStatus(user_id=new_user.id),
            ]
        )
        db.commit()

        ensure_legacy_email_statuses(db)

        legacy_status = db.get(UserEmailStatus, legacy_user.id)
        new_status = db.get(UserEmailStatus, new_user.id)
        assert legacy_status is not None
        assert legacy_status.verified_at is not None
        assert new_status is not None
        assert new_status.verified_at is None

    Base.metadata.drop_all(engine)
    engine.dispose()
