"""Configuration des exports CSV (analyse par LLM en phase 6)."""

from __future__ import annotations

from pathlib import Path

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class ExporterConfig(Config):
    separator: str = ","
    encoding: str = "utf-8"

    @classmethod
    def build(cls, key: str = "exporter", path: str | Path = DEFAULT_SETTINGS_PATH) -> ExporterConfig:
        return cls.from_yaml(path, key)
