"""Configuration de l'import : noms des onglets du tableur."""

from __future__ import annotations

from pathlib import Path

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class ImporterConfig(Config):
    entries_sheet: str = "Saisies"
    who5_sheet: str = "WHO-5"
    lists_sheet: str = "Listes"

    @classmethod
    def build(cls, key: str = "importer", path: str | Path = DEFAULT_SETTINGS_PATH) -> ImporterConfig:
        return cls.from_yaml(path, key)
