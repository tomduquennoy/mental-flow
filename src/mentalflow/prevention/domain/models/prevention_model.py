"""Informations de prévention : numéros d'aide vérifiés, rappel de bas de page, configuration."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class Helpline(BaseModel):
    name: str
    number: str
    description: str
    hours: str
    link: str | None = None  # par défaut tel:<chiffres du numéro>

    @property
    def href(self) -> str:
        return self.link or "tel:" + "".join(ch for ch in self.number if ch.isdigit() or ch == "+")


class PreventionInfo(BaseModel):
    last_verified: date
    source: str
    footer: str
    helplines: list[Helpline] = Field(min_length=1)


class PreventionConfig(Config):
    helplines_file: str = "settings/helplines.yaml"
    max_age_months: int = Field(default=6, ge=1)

    @classmethod
    def build(cls, key: str = "prevention", path: str | Path = DEFAULT_SETTINGS_PATH) -> PreventionConfig:
        return cls.from_yaml(path, key)


ONBOARDING_TEXT = (
    "Ce que Mental Flow est, et n'est pas.\n"
    "C'est un journal personnel pour suivre ton humeur, pas un outil de soin ni de diagnostic.\n"
    "Personne ne lit tes notes en temps réel et personne ne sera alerté.\n"
    "Si ça ne va pas, parles-en à un professionnel : psychologue, médecin traitant."
)
