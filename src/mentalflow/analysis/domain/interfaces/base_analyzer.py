"""Contrat des calculs : chiffres du jour, critères du jour, WHO-5, moyenne glissante."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd

from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.shared.domain.models.mood_model import (
    CriterionValue,
    DaySummary,
    Entry,
    QuestionnaireResponse,
    Who5Score,
)


class BaseAnalyzer(ABC):
    def __init__(self, config: AnalysisConfig, timezone: str) -> None:
        self._config = config
        self._timezone = timezone

    @property
    def config(self) -> AnalysisConfig:
        return self._config

    @abstractmethod
    def daily_summaries(self, entries: list[Entry]) -> list[DaySummary]: ...

    @abstractmethod
    def notes_frame(self, entries: list[Entry]) -> pd.DataFrame:
        """Une ligne par note, heure locale, prête pour les graphiques."""

    @abstractmethod
    def daily_frame(
        self, summaries: list[DaySummary], start: date | None = None, end: date | None = None
    ) -> pd.DataFrame:
        """Une ligne par jour calendaire, jours sans note à NaN (trous visibles)."""

    @abstractmethod
    def criteria_frame(self, entries: list[Entry]) -> pd.DataFrame:
        """Une ligne par jour noté, une colonne par critère (valeur du jour)."""

    @abstractmethod
    def day_values(self, entries: list[Entry]) -> dict[date, dict[str, CriterionValue]]:
        """Valeur du jour de chaque critère : la dernière saisie ce jour-là."""

    @abstractmethod
    def who5_scores(self, responses: list[QuestionnaireResponse]) -> list[Who5Score]: ...

    @abstractmethod
    def rolling_mood(self, summaries: list[DaySummary]) -> dict[date, float]: ...

    @abstractmethod
    def personal_low_threshold(self, summaries: list[DaySummary]) -> float | None: ...
