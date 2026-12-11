"""Contrat du service du journal : le seul point d'entrée des interfaces (ligne de commande, appli Streamlit).

Chaque lecture ou écriture de données prend le compte concerné (User) : en phase 4, l'interface passera le compte
connecté, sans autre changement ici.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

from mentalflow.analysis.domain.interfaces.base_analyzer import BaseAnalyzer
from mentalflow.exporters.domain.interfaces.base_exporter import BaseExporter
from mentalflow.importers.domain.interfaces.base_importer import BaseImporter, ImportFormatError
from mentalflow.journal.domain.models.journal_model import (
    Dashboard,
    Digest,
    ExportSummary,
    ImportSummary,
    NoteDraft,
    NoteResult,
    ReportSummary,
    StorageLocation,
    Who5Result,
    Who5Status,
)
from mentalflow.plots.domain.interfaces.base_plotter import BasePlotter
from mentalflow.plots.domain.interfaces.base_report_builder import BaseReportBuilder
from mentalflow.prevention.domain.interfaces.base_prevention_service import BasePreventionService
from mentalflow.prevention.domain.models.prevention_model import PreventionInfo
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import (
    Criterion,
    CriterionKind,
    CriterionValue,
    Entry,
    Quadrant,
    User,
    UserSettings,
)
from mentalflow.simulation.domain.interfaces.base_simulator import BaseSimulator
from mentalflow.storage.domain.interfaces.base_entry_repository import BaseEntryRepository

ImporterFactory = Callable[[Path], BaseImporter]
Clock = Callable[[], datetime]


class JournalError(ValueError):
    """Demande refusée : le message, en français, dit pourquoi."""


class NothingToImportError(ImportFormatError):
    """Aucune note ni aucun WHO-5 valide dans le fichier : la base n'est pas modifiée."""


class BaseJournalService(ABC):
    def __init__(
        self,
        app_config: AppConfig,
        repository: BaseEntryRepository,
        importer_factory: ImporterFactory,
        analyzer: BaseAnalyzer,
        prevention: BasePreventionService,
        plotter: BasePlotter,
        report_builder: BaseReportBuilder,
        exporter: BaseExporter,
        simulator: BaseSimulator,
        clock: Clock | None = None,
    ) -> None:
        self._app = app_config
        self._repository = repository
        self._importer_factory = importer_factory
        self._analyzer = analyzer
        self._prevention = prevention
        self._plotter = plotter
        self._report_builder = report_builder
        self._exporter = exporter
        self._simulator = simulator
        self._clock = clock

    # ---------- comptes et horloge ----------
    @abstractmethod
    def initialize(self) -> User:
        """Crée la base et les catalogues communs si besoin, renvoie le compte local."""

    @abstractmethod
    def account(self, simulation: bool = False) -> User:
        """Compte local, ou compte « simulation » des données fictives."""

    @abstractmethod
    def is_simulation(self, user: User) -> bool: ...

    @abstractmethod
    def now(self) -> datetime:
        """Maintenant, dans le fuseau de l'utilisateur (l'heure de l'appareil quand l'appli tourne en local)."""

    @abstractmethod
    def today(self) -> date:
        """Jour en cours (fuseau et heure de bascule appliqués)."""

    @abstractmethod
    def day_of(self, moment: datetime) -> date:
        """Jour auquel compte une note prise à ce moment (avant l'heure de bascule : la veille)."""

    # ---------- import et simulation ----------
    @abstractmethod
    def preview_import(self, path: Path) -> ImportSummary:
        """Lit le tableur sans rien enregistrer, pour montrer ce que l'import ferait."""

    @abstractmethod
    def import_file(self, path: Path) -> ImportSummary:
        """Remplace les notes déjà importées du tableur ; les notes saisies dans l'appli ne bougent pas."""

    @abstractmethod
    def simulate(self, days: int | None = None, seed: int | None = None, end_day: date | None = None) -> ImportSummary:
        """Données fictives, rangées dans le compte « simulation »."""

    # ---------- notes ----------
    @abstractmethod
    def add_note(self, user: User, draft: NoteDraft) -> NoteResult: ...

    @abstractmethod
    def update_note(self, user: User, entry_id: UUID, draft: NoteDraft) -> NoteResult: ...

    @abstractmethod
    def delete_note(self, user: User, entry_id: UUID) -> bool:
        """Suppression douce : la note peut être restaurée."""

    @abstractmethod
    def restore_note(self, user: User, entry_id: UUID) -> bool: ...

    @abstractmethod
    def get_note(self, user: User, entry_id: UUID) -> Entry | None: ...

    @abstractmethod
    def list_notes(self, user: User, start: date | None = None, end: date | None = None) -> list[Entry]: ...

    @abstractmethod
    def day_values(self, user: User, day: date) -> dict[str, CriterionValue]:
        """Valeurs des critères déjà saisies ce jour-là (la dernière saisie l'emporte), pour pré-remplir."""

    # ---------- WHO-5 ----------
    @abstractmethod
    def add_who5(self, user: User, answered_on: date, items: list[int | None]) -> Who5Result: ...

    @abstractmethod
    def who5_status(self, user: User) -> Who5Status: ...

    # ---------- réglages ----------
    @abstractmethod
    def settings(self, user: User) -> UserSettings:
        """Réglages enregistrés, ou réglages proposés tant que le premier lancement n'est pas terminé."""

    @abstractmethod
    def save_settings(self, settings: UserSettings) -> UserSettings: ...

    @abstractmethod
    def criteria(self, user: User) -> list[Criterion]:
        """Critères proposés : le catalogue commun, puis les critères personnels."""

    @abstractmethod
    def add_personal_criterion(self, user: User, label: str, kind: CriterionKind) -> Criterion: ...

    @abstractmethod
    def emotion_words(self, user: User) -> dict[str, Quadrant | None]: ...

    # ---------- lecture : tableau de bord, rapport, export, résumé ----------
    @abstractmethod
    def dashboard(self, user: User, start: date | None = None, end: date | None = None) -> Dashboard: ...

    @abstractmethod
    def report_html(self, user: User, start: date | None = None, end: date | None = None) -> str: ...

    @abstractmethod
    def build_report(
        self, user: User, output: Path, start: date | None = None, end: date | None = None
    ) -> ReportSummary: ...

    @abstractmethod
    def export(
        self, user: User, output_dir: Path, start: date | None = None, end: date | None = None
    ) -> ExportSummary: ...

    @abstractmethod
    def export_archive(self, user: User, start: date | None = None, end: date | None = None) -> bytes:
        """Les trois CSV dans une archive zip, pour un téléchargement."""

    @abstractmethod
    def digest(self, user: User, n_days: int = 14) -> Digest: ...

    # ---------- prévention ----------
    @abstractmethod
    def prevention_info(self) -> PreventionInfo: ...

    @abstractmethod
    def onboarding_text(self) -> str: ...

    def storage_location(self) -> StorageLocation:
        """Où sont enregistrées les notes (fichier sur l'ordinateur ou base en ligne)."""
        return StorageLocation(description=self._repository.describe(), online=self._repository.is_remote())

    @abstractmethod
    def helplines_stale(self) -> bool:
        """Vrai si les numéros d'aide n'ont pas été revérifiés depuis plus de six mois."""
