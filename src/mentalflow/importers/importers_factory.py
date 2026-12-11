"""Choisit l'importeur selon l'extension du fichier."""

from __future__ import annotations

from pathlib import Path

from mentalflow.importers.domain.interfaces.base_importer import BaseImporter, ImportFormatError
from mentalflow.importers.domain.models.importer_config import ImporterConfig
from mentalflow.importers.server_side.xlsx_importer import XlsxImporter
from mentalflow.shared.config.app_config import AppConfig


def build_importer(path: Path, config: ImporterConfig, app_config: AppConfig) -> BaseImporter:
    match Path(path).suffix.lower():
        case ".xlsx" | ".xlsm":
            return XlsxImporter(config, app_config)
        case suffix:
            raise ImportFormatError(
                f"format « {suffix or 'sans extension'} » non pris en charge : utilise le tableur .xlsx"
            )
