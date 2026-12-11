"""Import du tableur v2 : lignes valides gardées, lignes invalides signalées, critères personnels reconnus."""

from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from openpyxl import load_workbook

from mentalflow.importers.domain.interfaces.base_importer import ImportFormatError
from mentalflow.importers.domain.models.importer_config import ImporterConfig
from mentalflow.importers.importers_factory import build_importer
from mentalflow.importers.server_side.xlsx_importer import XlsxImporter
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.mood_model import CriterionKind, EntrySource, Quadrant, User

from ..conftest import TEMPLATE

DAY = date(2026, 12, 1)
USER = User(name="test")


def _read(path: Path):
    return XlsxImporter(ImporterConfig(), AppConfig()).read(path, USER)


@pytest.fixture
def report(write_workbook):
    rows = [
        {
            "date": DAY,
            "heure": time(8, 0),
            "bonheur": 3,
            "energie": 4,
            "tension": 6,
            "note": "Réveil difficile",
            "emotion_1": "Tristesse",
            "intensite_1": 6,
            "meditation_minutes": 10,
            "meteo": "pluie",
        },
        {
            "date": DAY,
            "heure": time(17, 0),
            "bonheur": 8,
            "energie": 7,
            "gros_changement": "oui",
            "declencheur": "travail",
            "situation": "Bonne nouvelle",
            "sommeil_coucher": time(23, 30),
            "sommeil_qualite": 6,
            "sport_minutes": 30,
            "musique": "oui",
            "meditation_minutes": 15,
            "meteo": "soleil",
        },
        {"date": DAY, "heure": "01:30", "bonheur": 5, "energie": 3},  # nuit du 1er au 2 : compte pour le 1er
        {"date": DAY, "heure": time(12, 0), "energie": 5},  # bonheur manquant : ligne ignorée
        {"date": "02/12/2026", "heure": "9h15", "bonheur": "6", "energie": 5, "tension": 12},  # tension hors échelle
    ]
    path = write_workbook(rows, who5=[[DAY, 3, 3, 3, 3, 3]], extra_columns=["meditation_minutes", "meteo"])
    return _read(path)


def test_valid_rows_are_imported(report) -> None:
    assert len(report.entries) == 4
    assert all(e.source is EntrySource.SPREADSHEET and e.user_id == USER.id for e in report.entries)
    assert [e.mood for e in report.entries] == [3, 8, 5, 6]


def test_note_after_midnight_keeps_its_day_and_real_instant(report) -> None:
    night = report.entries[2]
    assert night.local_date == DAY
    assert night.occurred_at == datetime(2026, 12, 2, 0, 30, tzinfo=UTC)


def test_emotions_criteria_and_major_change(report) -> None:
    morning, evening = report.entries[0], report.entries[1]
    assert morning.emotions[0].word == "tristesse"
    assert morning.emotions[0].intensity == 6
    assert morning.emotions[0].quadrant is Quadrant.UNPLEASANT_LOW
    values = {v.criterion_key: v for v in evening.criteria}
    assert values["sleep_quality"].value_num == 6
    assert values["sport_minutes"].value_num == 30
    assert (values["music"].value_num, values["music"].value_text) == (1.0, "oui")
    assert (values["sleep_bedtime"].value_num, values["sleep_bedtime"].value_text) == (23.5, "23:30")
    assert evening.is_major_change is True
    assert evening.major_change.trigger_category == "travail"
    assert morning.major_change is None


def test_invalid_values_are_reported_not_invented(report) -> None:
    assert any(w.startswith("ligne 5 ignorée") and "bonheur" in w for w in report.warnings)
    assert any("ligne 6, tension" in w for w in report.warnings)
    assert report.entries[3].tension is None


def test_personal_columns_become_personal_criteria(report) -> None:
    kinds = {c.key: c.kind for c in report.personal_criteria}
    assert kinds == {"meditation_minutes": CriterionKind.NUMBER, "meteo": CriterionKind.TEXT}
    assert all(c.is_personal for c in report.personal_criteria)
    values = {v.criterion_key: v for v in report.entries[0].criteria}
    assert values["meditation_minutes"].value_num == 10
    assert values["meteo"].value_text == "pluie"


def test_who5_rows(report) -> None:
    assert len(report.questionnaires) == 1
    assert report.questionnaires[0].items == [3, 3, 3, 3, 3]


def test_renamed_mandatory_column_stops_the_import(tmp_path: Path) -> None:
    workbook = load_workbook(TEMPLATE)
    workbook["Saisies"]["C1"] = "humeur"  # « bonheur » renommé
    path = tmp_path / "renomme.xlsx"
    workbook.save(path)
    with pytest.raises(ImportFormatError, match="bonheur"):
        _read(path)


def test_factory_refuses_other_formats(tmp_path: Path) -> None:
    with pytest.raises(ImportFormatError):
        build_importer(tmp_path / "notes.csv", ImporterConfig(), AppConfig())
    assert isinstance(build_importer(tmp_path / "notes.xlsx", ImporterConfig(), AppConfig()), XlsxImporter)
