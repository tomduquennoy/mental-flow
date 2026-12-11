"""Point de composition : construit les configurations et les services une seule fois (singleton).

C'est le seul fichier qui connaît les implémentations (server_side). Tout le reste dépend des interfaces
(domain/interfaces). Phase 3 : la même implémentation SQLAlchemy sert SQLite et Postgres ; pour une base en ligne,
les lectures sont gardées en mémoire (CachedEntryRepository), car chaque requête traverse le réseau.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mentalflow.analysis.domain.interfaces.base_analyzer import BaseAnalyzer
from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.analysis.server_side.pandas_analyzer import PandasAnalyzer
from mentalflow.backup.domain.interfaces.base_backup_service import BaseBackupService
from mentalflow.backup.domain.models.backup_model import BackupConfig
from mentalflow.backup.server_side.sqlalchemy_backup_service import SqlAlchemyBackupService
from mentalflow.exporters.domain.interfaces.base_exporter import BaseExporter
from mentalflow.exporters.domain.models.exporter_config import ExporterConfig
from mentalflow.exporters.server_side.csv_exporter import CsvExporter
from mentalflow.importers.domain.interfaces.base_importer import BaseImporter
from mentalflow.importers.domain.models.importer_config import ImporterConfig
from mentalflow.importers.importers_factory import build_importer
from mentalflow.journal.domain.interfaces.base_journal_service import BaseJournalService
from mentalflow.journal.server_side.journal_service import JournalService
from mentalflow.plots.domain.interfaces.base_plotter import BasePlotter
from mentalflow.plots.domain.interfaces.base_report_builder import BaseReportBuilder
from mentalflow.plots.domain.models.plot_config import PlotConfig
from mentalflow.plots.server_side.html_report_builder import HtmlReportBuilder
from mentalflow.plots.server_side.plotly_plotter import PlotlyPlotter
from mentalflow.prevention.domain.interfaces.base_prevention_service import BasePreventionService
from mentalflow.prevention.domain.models.prevention_model import PreventionConfig
from mentalflow.prevention.server_side.prevention_service import PreventionService
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.config.config import DEFAULT_SETTINGS_PATH
from mentalflow.simulation.domain.interfaces.base_simulator import BaseSimulator
from mentalflow.simulation.domain.models.simulation_config import SimulationConfig
from mentalflow.simulation.server_side.ar1_simulator import Ar1Simulator
from mentalflow.storage.domain.interfaces.base_entry_repository import BaseEntryRepository
from mentalflow.storage.domain.models.storage_config import StorageConfig
from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError
from mentalflow.storage.server_side.cached_entry_repository import CachedEntryRepository
from mentalflow.storage.server_side.sqlalchemy_engine import is_remote
from mentalflow.storage.server_side.sqlalchemy_entry_repository import SqlAlchemyEntryRepository

REMOTE_CACHE_SECONDS = 300.0  # base en ligne : une écriture faite ailleurs est vue au plus tard après 5 minutes


@dataclass(frozen=True)
class AppContext:
    settings_path: Path
    # configurations
    app_config: AppConfig
    storage_config: StorageConfig
    importer_config: ImporterConfig
    analysis_config: AnalysisConfig
    prevention_config: PreventionConfig
    plot_config: PlotConfig
    exporter_config: ExporterConfig
    simulation_config: SimulationConfig
    backup_config: BackupConfig
    # services, typés par leur interface
    repository: BaseEntryRepository
    analyzer: BaseAnalyzer
    prevention: BasePreventionService
    plotter: BasePlotter
    report_builder: BaseReportBuilder
    exporter: BaseExporter
    simulator: BaseSimulator
    journal: BaseJournalService
    backup: BaseBackupService  # copies et sauvegardes de la base (ligne de commande, tâche GitHub)

    @classmethod
    def build(cls, settings_path: str | Path = DEFAULT_SETTINGS_PATH) -> AppContext:
        path = Path(settings_path).expanduser().resolve()
        app_config = AppConfig.build(path=path)
        storage_config = StorageConfig.build(path=path)
        importer_config = ImporterConfig.build(path=path)
        analysis_config = AnalysisConfig.build(path=path)
        prevention_config = PreventionConfig.build(path=path)
        plot_config = PlotConfig.build(path=path)
        exporter_config = ExporterConfig.build(path=path)
        simulation_config = SimulationConfig.build(path=path)
        backup_config = BackupConfig.build(path=path)

        repository = build_repository(storage_config)
        analyzer = PandasAnalyzer(analysis_config, app_config.timezone)
        prevention = PreventionService(prevention_config, analysis_config)
        plotter = PlotlyPlotter(plot_config)
        report_builder = HtmlReportBuilder(plot_config, plotter)
        exporter = CsvExporter(exporter_config, app_config.timezone)
        simulator = Ar1Simulator(simulation_config, app_config)

        def importer_for(file: Path) -> BaseImporter:
            return build_importer(file, importer_config, app_config)

        journal = JournalService(
            app_config, repository, importer_for, analyzer, prevention, plotter, report_builder, exporter, simulator
        )
        backup = SqlAlchemyBackupService(backup_config, storage_config.database_url)
        return cls(
            settings_path=path,
            app_config=app_config,
            storage_config=storage_config,
            importer_config=importer_config,
            analysis_config=analysis_config,
            prevention_config=prevention_config,
            plot_config=plot_config,
            exporter_config=exporter_config,
            simulation_config=simulation_config,
            backup_config=backup_config,
            repository=repository,
            analyzer=analyzer,
            prevention=prevention,
            plotter=plotter,
            report_builder=report_builder,
            exporter=exporter,
            simulator=simulator,
            journal=journal,
            backup=backup,
        )


def build_repository(storage_config: StorageConfig) -> BaseEntryRepository:
    """Stockage SQLAlchemy ; avec mémoire des lectures pour une base en ligne (ou si cache_seconds le demande)."""
    repository: BaseEntryRepository = SqlAlchemyEntryRepository(storage_config)
    seconds = storage_config.cache_seconds
    if seconds is None:
        try:
            remote = is_remote(storage_config.database_url)
        except StorageUnavailableError:  # adresse illisible : l'appli l'expliquera au premier accès à la base
            remote = False
        seconds = REMOTE_CACHE_SECONDS if remote else 0.0
    if seconds > 0:
        repository = CachedEntryRepository(storage_config, repository, ttl_seconds=seconds)
    return repository


_CONTEXT: AppContext | None = None


def get_app_context(settings_path: str | Path | None = None) -> AppContext:
    """Renvoie le contexte unique ; le reconstruit seulement si on demande un autre fichier de réglages."""
    global _CONTEXT
    wanted = Path(settings_path or DEFAULT_SETTINGS_PATH).expanduser().resolve()
    if _CONTEXT is None or _CONTEXT.settings_path != wanted:
        reset_app_context()
        _CONTEXT = AppContext.build(wanted)
    return _CONTEXT


def reset_app_context() -> None:
    """Ferme les connexions et oublie le contexte (tests, changement de réglages)."""
    global _CONTEXT
    if _CONTEXT is not None:
        _CONTEXT.repository.close()
    _CONTEXT = None
