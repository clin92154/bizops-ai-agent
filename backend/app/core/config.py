"""Runtime configuration; do not put credentials in source or images."""
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    db_host: str = "db"
    db_port: int = 5432
    db_name: str = "bizops_dev"
    identity_db_password: SecretStr
    reader_db_password: SecretStr
    jwt_secret: SecretStr
    jwt_issuer: str = "bizops-auth"
    jwt_audience: str = "bizops-api"
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    db_pool_size: int = Field(default=3, ge=1, le=20)
    db_max_overflow: int = Field(default=2, ge=0, le=20)

    @field_validator("jwt_secret")
    @classmethod
    def strong_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < 32:
            raise ValueError("JWT signing key must be at least 32 bytes")
        return value

    def url(self, kind: Literal["identity", "reader"]) -> URL:
        password = self.identity_db_password if kind == "identity" else self.reader_db_password
        return URL.create("postgresql+psycopg", username=f"bizops_{kind}",
                          password=password.get_secret_value(), host=self.db_host,
                          port=self.db_port, database=self.db_name)


@lru_cache
def get_settings() -> Settings:
    return Settings()
