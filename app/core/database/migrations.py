from secrets import token_hex

from sqlalchemy import inspect, select
from sqlalchemy.engine import Connection

from app.core.credentials import hash_password, normalize_username
from app.dao.auth import create_account
from app.models.auth import accounts
from app.models.work_item import users


def migrate_defects(connection: Connection, schema: str) -> None:
    inspector = inspect(connection)
    defect_columns = {column["name"] for column in inspector.get_columns("defects", schema=schema)}
    for column in ("reproduction_steps", "expected_result", "actual_result"):
        if column not in defect_columns:
            connection.exec_driver_sql(f"ALTER TABLE defects ADD COLUMN {column} TEXT")
    if "description" in defect_columns:
        connection.exec_driver_sql("""
            UPDATE defects
            SET actual_result = description
            WHERE nullif(btrim(actual_result), '') IS NULL
              AND nullif(btrim(description), '') IS NOT NULL
        """)
        connection.exec_driver_sql("ALTER TABLE defects RENAME COLUMN description TO legacy_description")
        connection.exec_driver_sql("ALTER TABLE defects ALTER COLUMN legacy_description DROP NOT NULL")
    transitions = {column["name"] for column in inspector.get_columns("defect_transitions", schema=schema)}
    if "actor" not in transitions:
        connection.exec_driver_sql("ALTER TABLE defect_transitions ADD COLUMN actor VARCHAR(16)")
    if "note" not in transitions:
        connection.exec_driver_sql("ALTER TABLE defect_transitions ADD COLUMN note TEXT")


def migrate_accounts(connection: Connection, schema: str, fresh: bool) -> None:
    inspector = inspect(connection)
    for table, constraint in (
        ("auth_accounts", "auth_accounts_username_check"),
        ("auth_mcp_tokens", "auth_mcp_tokens_username_check"),
    ):
        checks = inspector.get_check_constraints(table, schema=schema)
        if any(check["name"] == constraint for check in checks):
            connection.exec_driver_sql(f"ALTER TABLE {table} DROP CONSTRAINT {constraint}")
    connection.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS auth_mcp_tokens_digest_uq ON auth_mcp_tokens (token_hash)")
    columns = inspector.get_columns("users", schema=schema)
    legacy = not any(column["name"] == "username" for column in columns)
    if not legacy and not fresh:
        return

    existing = set(connection.scalars(select(accounts.c.username)))
    linked = set()
    if legacy:
        connection.exec_driver_sql(
            "ALTER TABLE users ADD COLUMN username VARCHAR(16) CONSTRAINT users_username_fk REFERENCES auth_accounts (username)"
        )
        for row in connection.execute(select(users.c.id, users.c.name, users.c.email).order_by(users.c.id)).mappings():
            candidates = (normalize_username(row["name"]), normalize_username((row["email"] or "").partition("@")[0]))
            username = next((candidate for candidate in candidates if candidate and candidate not in linked), None)
            if username is None:
                username = f"u{row['id']:x}"[-16:]
                while username in existing:
                    username = "user" + token_hex(5)
            if username not in existing:
                create_account(connection, username, hash_password(username))
                existing.add(username)
            connection.execute(users.update().where(users.c.id == row["id"]).values(username=username))
            linked.add(username)
        connection.exec_driver_sql("ALTER TABLE users ALTER COLUMN username SET NOT NULL")
        connection.exec_driver_sql("CREATE UNIQUE INDEX users_username_uq ON users (username)")

    for username in sorted((existing | {"ahern", "codex"}) - linked):
        if username not in existing:
            create_account(connection, username, hash_password(username))
        connection.execute(users.insert().values(name=username, username=username))
