from unittest.mock import MagicMock, patch

from app.scripts import provision_app_database_user


def _mock_database_connection(role_exists: bool) -> tuple[MagicMock, MagicMock]:
    cursor = MagicMock()
    cursor.fetchone.return_value = (1,) if role_exists else None
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    return connection, cursor


def test_provisions_restricted_database_role_and_grants(monkeypatch):
    connection, cursor = _mock_database_connection(role_exists=False)
    monkeypatch.setenv("DATABASE_ADMIN_URL", "postgresql://admin:secret@db/powerwise")
    monkeypatch.setenv("DATABASE_APP_USER", "powerwise_app")
    monkeypatch.setenv("DATABASE_APP_PASSWORD", "long-app-password")
    monkeypatch.setenv("DATABASE_NAME", "powerwise")

    with patch.object(provision_app_database_user.psycopg, "connect", return_value=connection) as connect:
        provision_app_database_user.main()

    connect.assert_called_once_with("postgresql://admin:secret@db/powerwise")
    assert cursor.execute.call_count == 6
    role_statement = cursor.execute.call_args_list[1].args[0]
    assert role_statement.as_string(None).startswith("CREATE ROLE ")


def test_updates_password_for_existing_database_role(monkeypatch):
    connection, cursor = _mock_database_connection(role_exists=True)
    monkeypatch.setenv("DATABASE_ADMIN_URL", "postgresql://admin:secret@db/powerwise")
    monkeypatch.setenv("DATABASE_APP_USER", "powerwise_app")
    monkeypatch.setenv("DATABASE_APP_PASSWORD", "long-app-password")

    with patch.object(provision_app_database_user.psycopg, "connect", return_value=connection):
        provision_app_database_user.main()

    role_statement = cursor.execute.call_args_list[1].args[0]
    assert role_statement.as_string(None).startswith("ALTER ROLE ")
