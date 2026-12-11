"""Contrat d'un import de fichier vers les modèles métier."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from mentalflow.importers.domain.models.importer_config import ImporterConfig
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import ImportReport, User


class ImportFormatError(ValueError):
    """Le fichier ne respecte pas le contrat de colonnes : rien n'est importé."""


class BaseImporter(ABC):
    def __init__(self, config: ImporterConfig, app_config: AppConfig) -> None:
        self._config = config
        self._app = app_config

    @abstractmethod
    def read(self, path: Path, user: User) -> ImportReport:
        """Lit le fichier. Les lignes invalides sont écartées et signalées dans report.warnings."""
