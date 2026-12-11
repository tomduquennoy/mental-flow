"""Configuration générale : utilisateur local, fuseau horaire, heure de bascule du jour."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class AppConfig(Config):
    user_name: str = "moi"
    timezone: str = "Europe/Paris"
    day_cutoff_hour: int = Field(default=4, ge=0, le=12)

    @classmethod
    def build(cls, key: str = "app", path: str | Path = DEFAULT_SETTINGS_PATH) -> AppConfig:
        return cls.from_yaml(path, key)
