"""Runtime configuration; do not put credentials in source or images."""
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    db_host: str = "db"
    db_port: int = 5432
    db_name: str = "bizops_dev"
    identity_db_password: SecretStr
    reader_db_password: SecretStr
    runtime_db_password: SecretStr | None = None
    llm_provider: Literal["fake", "openai"] = "fake"
    openai_api_key: SecretStr | None = None
    openai_model: str = ""
    agent_deadline_seconds: int = Field(default=120, ge=10, le=600)
    agent_lease_seconds: int = Field(default=60, ge=5, le=600)
    agent_max_attempts: int = Field(default=3, ge=1, le=5)
    agent_model_timeout: float = Field(default=8, gt=0, le=30)
    agent_model_calls: int = Field(default=2, ge=1, le=3)
    agent_max_output_tokens: int = Field(default=512, ge=128, le=2048)
    agent_max_total_tokens: int = Field(default=4096, ge=512, le=16384)
    agent_queue_limit: int = Field(default=20, ge=1, le=100)
    agent_poll_seconds: float = Field(default=0.5, ge=0.1, le=10)
    otel_exporter_otlp_traces_endpoint: str = ""
    db_pool_size: int = Field(default=3, ge=1, le=20)
    db_max_overflow: int = Field(default=2, ge=0, le=20)

    def url(self, kind: Literal["identity", "reader", "runtime"]) -> URL:
        password = {"identity": self.identity_db_password, "reader": self.reader_db_password,
                    "runtime": self.runtime_db_password}[kind]
        if password is None or not password.get_secret_value():
            raise ValueError(f"Missing {kind} database password")
        return URL.create("postgresql+psycopg", username=f"bizops_{kind}",
                          password=password.get_secret_value(), host=self.db_host,
                          port=self.db_port, database=self.db_name)


class Settings(RuntimeSettings):
    jwt_secret: SecretStr
    jwt_issuer: str = "bizops-auth"
    jwt_audience: str = "bizops-api"
    access_token_minutes: int = Field(default=15, ge=1, le=60)

    @field_validator("jwt_secret")
    @classmethod
    def strong_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < 32:
            raise ValueError("JWT signing key must be at least 32 bytes")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
