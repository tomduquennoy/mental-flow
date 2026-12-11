"""Contrat des graphiques."""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd
import plotly.graph_objects as go

from mentalflow.plots.domain.models.plot_config import PlotConfig
from mentalflow.shared.domain.models.mood_model import Who5Score


class BasePlotter(ABC):
    def __init__(self, config: PlotConfig) -> None:
        self._config = config

    @abstractmethod
    def timeline_figure(self, notes: pd.DataFrame, daily: pd.DataFrame) -> go.Figure:
        """Notes à leur heure réelle + moyenne du jour avec barre plus bas – plus haut, trous les jours sans note."""

    @abstractmethod
    def mood_energy_figure(self, notes: pd.DataFrame) -> go.Figure:
        """Plan bonheur x énergie (modèle circumplexe), une bulle par combinaison notée."""

    @abstractmethod
    def who5_figure(self, scores: list[Who5Score]) -> go.Figure: ...
