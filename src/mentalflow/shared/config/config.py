"""Classe de base des configurations : lecture depuis YAML, JSON ou dict."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import BaseModel, ConfigDict


def _find_project_root() -> Path:
    """Racine du projet : MENTALFLOW_HOME si défini, sinon le premier parent qui contient settings/settings.yaml."""
    env = os.environ.get("MENTALFLOW_HOME")
    if env:
        return Path(env).expanduser().resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "settings" / "settings.yaml").is_file():
            return parent
    return Path.cwd()


PROJECT_ROOT = _find_project_root()
DEFAULT_SETTINGS_PATH = PROJECT_ROOT / "settings" / "settings.yaml"


class Config(BaseModel):
    """Base commune : une config se construit depuis une section d'un fichier."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> Self:
        return cls.model_validate(data or {})

    @classmethod
    def from_yaml(cls, path: str | Path = DEFAULT_SETTINGS_PATH, key: str | None = None) -> Self:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        return cls.from_dict(data.get(key) if key else data)

    @classmethod
    def from_json(cls, path: str | Path, key: str | None = None) -> Self:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return cls.from_dict(data.get(key) if key else data)


def resolve_path(path: str | Path) -> Path:
    """Chemin relatif = relatif à la racine du projet, pas au dossier courant."""
    path = Path(path).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path
