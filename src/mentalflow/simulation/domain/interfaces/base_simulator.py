"""Contrat d'un générateur de données fictives."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import ImportReport, User
from mentalflow.simulation.domain.models.simulation_config import SimulationConfig


class BaseSimulator(ABC):
    def __init__(self, config: SimulationConfig, app_config: AppConfig) -> None:
        self._config = config
        self._app = app_config

    @property
    def config(self) -> SimulationConfig:
        return self._config

    @abstractmethod
    def simulate(self, user: User, days: int, end_day: date, seed: int) -> ImportReport:
        """Notes et WHO-5 fictifs, reproductibles avec la même graine."""
