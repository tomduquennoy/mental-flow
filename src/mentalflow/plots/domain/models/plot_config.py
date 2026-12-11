"""Configuration des graphiques et du rapport HTML."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH, Config


class PlotConfig(Config):
    title: str = "Mental Flow"
    offline: bool = True  # True : Plotly embarqué, le rapport s'ouvre sans internet
    table_days: int = Field(default=30, ge=1)

    @classmethod
    def build(cls, key: str = "plots", path: str | Path = DEFAULT_SETTINGS_PATH) -> PlotConfig:
        return cls.from_yaml(path, key)


class Palette:
    """Couleurs validées (palette catégorielle de référence, 3 premières teintes) et encres de texte."""

    MOOD = "#257de0"
    ENERGY = "#f47230"
    TENSION = "#00b894"
    SURFACE = "#ffffff"
    TEXT = "#191919"
    TEXT_SECONDARY = "#666666"
    GRID = "#e6e6e6"
    REFERENCE_LINE = "#8c8c8c"
