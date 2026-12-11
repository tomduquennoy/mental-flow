"""Paramètres de la simulation : des données fictives pour tester les graphiques et, en phase 5, les modèles."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class SimulationConfig(Config):
    seed: int = 42
    days: int = Field(default=120, ge=1, le=3650)
    mean_mood: float = Field(default=6.0, ge=0, le=10)
    phi: float = Field(default=0.5, ge=0, lt=1)  # inertie d'un jour à l'autre
    daily_sd: float = Field(default=1.2, ge=0)  # écart-type de l'humeur du jour
    within_day_sd: float = Field(default=0.8, ge=0)
    p_day_without_note: float = Field(default=0.15, ge=0, le=1)
    p_swing: float = Field(default=0.08, ge=0, le=1)  # saute d'humeur dans la journée

    @classmethod
    def build(cls, key: str = "simulation", path: str | Path = DEFAULT_SETTINGS_PATH) -> SimulationConfig:
        return cls.from_yaml(path, key)
