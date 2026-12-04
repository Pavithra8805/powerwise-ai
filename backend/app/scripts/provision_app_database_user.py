import os

import psycopg
from psycopg import sql


def main() -> None:
    admin_url = os.environ["DATABASE_ADMIN_URL"]
    app_user = os.environ["DATABASE_APP_USER"]
    app_password = os.environ["DATABASE_APP_PASSWORD"]
    database_name = os.environ.get("DATABASE_NAME", "powerwise")

    with psycopg.connect(admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (app_user,))
            role_exists = cursor.fetchone() is not None
            action = "ALTER ROLE" if role_exists else "CREATE ROLE"
            cursor.execute(
                sql.SQL("{} {} WITH LOGIN PASSWORD {}").format(
                    sql.SQL(action),
                    sql.Identifier(app_user),
                    sql.Literal(app_password),
                )
            )
            cursor.execute(
                sql.SQL("GRANT CONNECT, TEMPORARY ON DATABASE {} TO {}").format(
                    sql.Identifier(database_name),
                    sql.Identifier(app_user),
                )
            )
            cursor.execute(
                sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                    sql.Identifier(app_user)
                )
            )
            cursor.execute(
                sql.SQL(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}"
                ).format(
                    sql.Identifier(app_user)
                )
            )
            cursor.execute(
                sql.SQL(
                    "GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {}"
                ).format(
                    sql.Identifier(app_user)
                )
            )


if __name__ == "__main__":
    main()
