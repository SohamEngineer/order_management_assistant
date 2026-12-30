"""Application settings, loaded from environment variables and `backend/.env`."""

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import SecretStr, field_validator, model_validator , Field
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from decimal import Decimal


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Order Management Assistant API"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "mysql+asyncmy://restaurant_app:change-me@127.0.0.1:3307/restaurant_db"
    # NoDecode: accept a comma separated string instead of requiring JSON.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # Unset means "enabled everywhere except production".
    docs_enabled: bool | None = None
    # Signs the login tokens. At least 32 characters. Never commit the real value.
    jwt_secret_key: SecretStr = SecretStr("")
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # Cloudflare R2 stores the food images. Leave empty to switch image upload off.
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: SecretStr = SecretStr("")
    r2_bucket: str = ""
    r2_public_url: str = ""
        # Prices. 0.05 means 5% tax.
    tax_rate: Decimal = Field(default=Decimal("0.05"), ge=0, le=1, decimal_places=4)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")

    @field_validator("database_url")
    @classmethod
    def use_async_mariadb_driver(cls, value: str) -> str:
        """Normalize plain MariaDB/MySQL URLs to SQLAlchemy's async driver."""
        for prefix in ("mariadb://", "mysql://"):
            if value.startswith(prefix):
                return "mysql+asyncmy://" + value.removeprefix(prefix)
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def reject_unsafe_production_config(self) -> Self:
        if self.environment == "production":
            if not self.database_url.startswith(("mysql+asyncmy://", "mariadb+asyncmy://")):
                raise ValueError("DATABASE_URL must use the MariaDB async driver in production")
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must not contain '*' in production")
        return self

    @model_validator(mode="after")
    def require_strong_jwt_secret(self) -> Self:
        secret = self.jwt_secret_key.get_secret_value()
        if not secret and self.environment in ("local", "test"):
            # A random key for development: everyone is signed out when the server restarts.
            self.jwt_secret_key = SecretStr(secrets.token_urlsafe(48))
        elif len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long")
        return self

    @property
    def cookie_secure(self) -> bool:
        # Secure cookies need HTTPS, which local development does not have.
        return self.environment in ("staging", "production")

    @property
    def show_docs(self) -> bool:
        if self.docs_enabled is None:
            return self.environment != "production"
        return self.docs_enabled

    @property
    def json_logs(self) -> bool:
        return self.environment in ("staging", "production")

    @property
    def r2_configured(self) -> bool:
        return all(
            (
                self.r2_account_id,
                self.r2_access_key_id,
                self.r2_secret_access_key.get_secret_value(),
                self.r2_bucket,
                self.r2_public_url,
            )
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
