from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


APP_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = APP_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        env_prefix="TRACEIT_",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    demo: bool = False
    pg_host: str = Field(default="127.0.0.1", validation_alias="PGHOST")
    pg_port: int = Field(default=6102, ge=1, le=65535, validation_alias="PGPORT")
    pg_database: str = Field(default="traceit", validation_alias="PGDATABASE")
    pg_user: str = Field(default="traceit", validation_alias="PGUSER")
    pg_password: SecretStr | None = Field(default=None, validation_alias="PGPASSWORD")

    @property
    def database_schema(self) -> str:
        return "traceit_demo" if self.demo else "traceit"

    def postgres_parameters(self) -> dict[str, str | int]:
        parameters = {
            "host": self.pg_host,
            "port": self.pg_port,
            "dbname": self.pg_database,
            "user": self.pg_user,
            "connect_timeout": 5,
            "client_encoding": "UTF8",
            "application_name": "traceit",
            "options": f"-c search_path={self.database_schema}",
        }
        if self.pg_password is not None:
            parameters["password"] = self.pg_password.get_secret_value()
        return parameters
