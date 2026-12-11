"""Contrat des sauvegardes : copier une base dans une autre, écrire une sauvegarde datée, la restaurer.

Une base se désigne par son adresse (MENTALFLOW_DATABASE_URL) : un fichier SQLite ou une base Postgres en ligne.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from mentalflow.backup.domain.models.backup_model import BackupConfig, BackupSummary, CopySummary


class BaseBackupService(ABC):
    def __init__(self, config: BackupConfig, database_url: str) -> None:
        self._config = config
        self._database_url = database_url  # base de l'appli : source ou cible par défaut

    @abstractmethod
    def copy(self, source_url: str | None, target_url: str | None, replace: bool = False) -> CopySummary:
        """Copie toutes les tables (tous les comptes, notes supprimées comprises). None = la base de l'appli.

        Refuse d'écrire dans une base qui contient déjà des notes, sauf avec replace=True (elle est alors vidée).
        Tout ou rien : en cas d'erreur, la base cible reste comme avant.
        """

    @abstractmethod
    def backup(
        self, source_url: str | None = None, folder: Path | None = None, passphrase: str | None = None
    ) -> BackupSummary:
        """Sauvegarde datée : un fichier SQLite, chiffré si une phrase de passe est donnée."""

    @abstractmethod
    def restore(
        self, backup_file: Path, passphrase: str | None = None, target_url: str | None = None, replace: bool = False
    ) -> CopySummary:
        """Remet une sauvegarde (chiffrée ou non) dans une base. Sans cible : un fichier SQLite à côté de la sauvegarde."""

    @abstractmethod
    def describe(self, url: str | None = None) -> str:
        """La base en une ligne, sans mot de passe."""
