"""Configuration du stockage : l'adresse de la base vient du .env (ou des secrets Streamlit), le reste du YAML."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, PROJECT_ROOT, Config


class StorageEnvConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    database_url: str = "sqlite:///data/mentalflow.db"
    cache_seconds: float | None = None  # MENTALFLOW_CACHE_SECONDS l'emporte sur le YAML (tests)


class StorageYamlConfig(Config):
    echo_sql: bool = False
    cache_seconds: float | None = None


class StorageConfig(Config):
    database_url: str
    echo_sql: bool = False
    cache_seconds: float | None = None  # None : automatique (décidé dans initializer.py selon la base)

    @classmethod
    def build(
        cls, key: str = "storage", env_prefix: str = "MENTALFLOW_", path: str | Path = DEFAULT_SETTINGS_PATH
    ) -> StorageConfig:
        env = StorageEnvConfig(_env_prefix=env_prefix)
        yml = StorageYamlConfig.from_yaml(path, key)
        url = env.database_url
        if url.startswith("sqlite:///") and not url.startswith("sqlite:////") and ":memory:" not in url:
            # chemin SQLite relatif = relatif à la racine du projet, pas au dossier courant
            url = "sqlite:///" + str(PROJECT_ROOT / url.removeprefix("sqlite:///"))
        cache = env.cache_seconds if env.cache_seconds is not None else yml.cache_seconds
        return cls(database_url=url, echo_sql=yml.echo_sql, cache_seconds=cache)
