"""Contrat de la prévention : numéros, fraîcheur des numéros, messages sobres."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.prevention.domain.models.prevention_model import PreventionConfig, PreventionInfo
from mentalflow.shared.domain.models.mood_model import ContextMessage, Entry, Who5Score


class BasePreventionService(ABC):
    def __init__(self, config: PreventionConfig, analysis_config: AnalysisConfig) -> None:
        self._config = config
        self._analysis = analysis_config

    @abstractmethod
    def info(self) -> PreventionInfo: ...

    @abstractmethod
    def is_stale(self, today: date) -> bool:
        """Vrai si les numéros n'ont pas été revérifiés depuis plus de max_age_months."""

    @abstractmethod
    def onboarding_text(self) -> str: ...

    @abstractmethod
    def note_messages(self, entry: Entry) -> list[ContextMessage]:
        """Message affiché juste après l'enregistrement d'une note, si elle le justifie."""

    @abstractmethod
    def context_messages(
        self,
        entries: list[Entry],
        rolling: dict[date, float],
        personal_threshold: float | None,
        who5_scores: list[Who5Score],
        reference_day: date,
    ) -> list[ContextMessage]:
        """Messages sobres, jamais alarmistes. Aucune analyse des textes libres."""
