"""Outils partagés des tests : notes de test, tableur rempli à partir du modèle, contexte isolé.

Par défaut chaque test a sa base SQLite jetable. Avec MENTALFLOW_TEST_POSTGRES_URL (GitHub Actions, ou un Postgres
local), les mêmes tests tournent sur une vraie base Postgres, vidée avant chaque test.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from openpyxl import load_workbook

from mentalflow.importers.importers_factory import build_importer
from mentalflow.initializer import AppContext, get_app_context, reset_app_context
from mentalflow.journal.server_side.journal_service import JournalService
from mentalflow.shared.config.config import PROJECT_ROOT
from mentalflow.shared.domain.engine.day_clock import occurred_at_from_sheet
from mentalflow.shared.domain.models.mood_model import Entry
from mentalflow.storage.server_side.sqlalchemy_engine import make_engine
from mentalflow.storage.server_side.sqlalchemy_tables import Base

TEMPLATE = PROJECT_ROOT / "templates" / "mental-flow-modele-saisie-v2.xlsx"
TIMEZONE = "Europe/Paris"
CUTOFF = 4
POSTGRES_ENV = "MENTALFLOW_TEST_POSTGRES_URL"


def empty_postgres(url: str) -> str:
    """Vide la base Postgres de test (toutes les tables de Mental Flow) et rend son adresse."""
    engine = make_engine(url)
    try:
        Base.metadata.drop_all(engine)
    finally:
        engine.dispose()
    return url


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """Base jetable du test : un fichier SQLite, ou la base Postgres de test vidée."""
    postgres = os.environ.get(POSTGRES_ENV)
    return empty_postgres(postgres) if postgres else f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def user_id() -> UUID:
    return uuid4()


@pytest.fixture
def make_entry(user_id: UUID) -> Callable[..., Entry]:
    """Une note comme dans le tableur : jour concerné + heure locale (avant 4 h = nuit suivante)."""

    def _make(day: date, hour: int = 12, minute: int = 0, mood: int = 5, energy: int = 5, **fields) -> Entry:
        return Entry(
            user_id=fields.pop("user", user_id),
            occurred_at=occurred_at_from_sheet(day, time(hour, minute), TIMEZONE, CUTOFF),
            local_date=day,
            mood=mood,
            energy=energy,
            **fields,
        )

    return _make


@pytest.fixture
def write_workbook(tmp_path: Path) -> Callable[..., Path]:
    """Copie du modèle v2 avec des lignes dans Saisies (et WHO-5), comme le remplirait Tom."""

    def _write(
        rows: list[dict[str, object]],
        who5: list[list[object]] | None = None,
        extra_columns: list[str] | None = None,
        name: str = "saisies.xlsx",
    ) -> Path:
        workbook = load_workbook(TEMPLATE)
        sheet = workbook["Saisies"]
        header = [cell.value for cell in sheet[1] if cell.value is not None]
        for extra in extra_columns or []:
            header.append(extra)
            sheet.cell(row=1, column=len(header), value=extra)
        for row_index, row in enumerate(rows, start=2):
            for key, value in row.items():
                sheet.cell(row=row_index, column=header.index(key) + 1, value=value)
        for row_index, values in enumerate(who5 or [], start=2):
            for column_index, value in enumerate(values, start=1):
                workbook["WHO-5"].cell(row=row_index, column=column_index, value=value)
        path = tmp_path / name
        workbook.save(path)
        return path

    return _write


@pytest.fixture
def app_context(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[AppContext]:
    """Contexte complet branché sur une base jetable."""
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", database_url)
    reset_app_context()
    yield get_app_context()
    reset_app_context()


@pytest.fixture
def journal_at(app_context: AppContext) -> Callable[[datetime], JournalService]:
    """Service du journal dont l'horloge est figée au moment donné (même base que app_context)."""

    def _make(moment: datetime) -> JournalService:
        c = app_context
        return JournalService(
            c.app_config,
            c.repository,
            lambda path: build_importer(path, c.importer_config, c.app_config),
            c.analyzer,
            c.prevention,
            c.plotter,
            c.report_builder,
            c.exporter,
            c.simulator,
            clock=lambda: moment,
        )

    return _make
