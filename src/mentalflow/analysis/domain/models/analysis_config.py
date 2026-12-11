"""Seuils des calculs. Chaque seuil est un paramètre, jamais un nombre caché dans le code."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class AnalysisConfig(Config):
    low_mood_threshold: int = Field(default=2, ge=0, le=10)
    rolling_window_days: int = Field(default=7, ge=1)
    min_days_for_baseline: int = Field(default=28, ge=7)
    baseline_quantile: float = Field(default=0.10, gt=0, lt=0.5)
    min_noted_days_in_window: int = Field(default=3, ge=1)
    who5_low_threshold: int = Field(default=50, ge=0, le=100)

    @classmethod
    def build(cls, key: str = "analysis", path: str | Path = DEFAULT_SETTINGS_PATH) -> AnalysisConfig:
        return cls.from_yaml(path, key)
