from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.schema import CreateSchema

from app.configs.config import Settings
from app.core.database.migrations import migrate_accounts, migrate_defects
from app.core.database.seed import seed_demo
from app.models.auth import metadata


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = create_engine(
            "postgresql+psycopg2://",
            connect_args=settings.postgres_parameters(),
            pool_pre_ping=True,
            hide_parameters=True,
        )

    def initialize(self) -> None:
        schema = self.settings.database_schema
        with self.engine.begin() as connection:
            connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:application), hashtext(:schema))"),
                {"application": "Traceit schema", "schema": schema},
            )
            connection.execute(CreateSchema(schema, if_not_exists=True))
            inspector = inspect(connection)
            first_start = not inspector.has_table("projects", schema=schema)
            metadata.create_all(connection)
            migrate_defects(connection, schema)
            migrate_accounts(connection, schema, first_start)
            if first_start and self.settings.demo:
                seed_demo(connection)

    @contextmanager
    def transaction(self, *, read_only: bool = False) -> Iterator[Connection]:
        with self.engine.begin() as connection:
            if read_only:
                connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            yield connection

    def dispose(self) -> None:
        self.engine.dispose()
