"""Настройки приложения (pydantic-settings + .env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mode: str = "DEV"
    docs_user: str = "docs"
    docs_password: str = "docssecret"
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    database_path: str = "app.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def normalize_mode(mode: str) -> str:
    m = mode.strip().upper()
    if m not in ("DEV", "PROD"):
        raise ValueError(f"Недопустимый MODE={mode!r}. Допустимо: DEV, PROD.")
    return m
