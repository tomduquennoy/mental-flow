"""Contrat des exports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from mentalflow.exporters.domain.models.exporter_config import ExporterConfig
from mentalflow.shared.domain.models.mood_model import Criterion, DaySummary, Entry, Who5Score


class BaseExporter(ABC):
    def __init__(self, config: ExporterConfig, timezone: str) -> None:
        self._config = config
        self._timezone = timezone

    @abstractmethod
    def export_notes(self, entries: list[Entry], personal_criteria: list[Criterion], path: Path) -> int:
        """Une ligne par note, mêmes colonnes que l'onglet Saisies (réimportable)."""

    @abstractmethod
    def export_daily(self, summaries: list[DaySummary], path: Path) -> int: ...

    @abstractmethod
    def export_who5(self, scores: list[Who5Score], path: Path) -> int: ...
