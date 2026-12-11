"""Export CSV : mêmes colonnes que l'onglet Saisies, et un aller-retour export puis import sans perte."""

import csv
from datetime import date
from pathlib import Path

from mentalflow.analysis.domain.engine.daily_stats import summarize_days
from mentalflow.exporters.domain.models.exporter_config import ExporterConfig
from mentalflow.exporters.server_side.csv_exporter import CsvExporter
from mentalflow.importers.domain.models.importer_config import ImporterConfig
from mentalflow.importers.server_side.xlsx_importer import XlsxImporter
from mentalflow.shared.config.app_config import AppConfig
from mentalflow.shared.domain.models.columns_model import SAISIES_COLUMNS, DailyColumn
from mentalflow.shared.domain.models.mood_model import (
    Criterion,
    CriterionKind,
    CriterionValue,
    EmotionTag,
    MajorChange,
    User,
)

D1, D2 = date(2026, 12, 1), date(2026, 12, 2)
PERSONAL = [
    Criterion(key="meditation_minutes", label="meditation_minutes", kind=CriterionKind.NUMBER, is_personal=True)
]


def _entries(make_entry):
    return [
        make_entry(
            D1,
            8,
            mood=3,
            energy=4,
            tension=6,
            note="Réveil, difficile",
            emotions=[EmotionTag(word="tristesse", intensity=6)],
        ),
        make_entry(
            D1,
            17,
            mood=8,
            energy=7,
            is_major_change=True,
            major_change=MajorChange(trigger_category="travail"),
            criteria=[
                CriterionValue(criterion_key="sleep_bedtime", value_num=23.5, value_text="23:30"),
                CriterionValue(criterion_key="music", value_num=1, value_text="oui"),
                CriterionValue(criterion_key="meditation_minutes", value_num=10),
            ],
        ),
        make_entry(D1, 1, 30, mood=5, energy=3, recorded_late=True),
        make_entry(D2, 9, mood=6, energy=5),
    ]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_notes_csv_has_the_spreadsheet_columns(tmp_path: Path, make_entry) -> None:
    path = tmp_path / "notes.csv"
    assert CsvExporter(ExporterConfig(), "Europe/Paris").export_notes(_entries(make_entry), PERSONAL, path) == 4
    with open(path, encoding="utf-8") as handle:
        assert handle.readline().strip().split(",") == [*SAISIES_COLUMNS, "meditation_minutes"]
    night = _read_csv(path)[2]
    assert (night["date"], night["heure"], night["saisi_apres_coup"]) == ("2026-12-01", "01:30", "oui")


def test_export_then_import_gives_back_the_same_notes(tmp_path: Path, make_entry, write_workbook) -> None:
    entries = _entries(make_entry)
    path = tmp_path / "notes.csv"
    CsvExporter(ExporterConfig(), "Europe/Paris").export_notes(entries, PERSONAL, path)
    rows = [{k: v for k, v in row.items() if v != ""} for row in _read_csv(path)]
    workbook = write_workbook(rows, extra_columns=["meditation_minutes"])
    report = XlsxImporter(ImporterConfig(), AppConfig()).read(workbook, User(name="test"))
    assert report.warnings == []
    for before, after in zip(entries, report.entries, strict=True):
        assert (after.local_date, after.occurred_at, after.mood, after.energy, after.tension) == (
            before.local_date,
            before.occurred_at,
            before.mood,
            before.energy,
            before.tension,
        )
        assert after.note == before.note
        assert [(e.word, e.intensity) for e in after.emotions] == [(e.word, e.intensity) for e in before.emotions]
        assert {(v.criterion_key, v.value_num) for v in after.criteria} == {
            (v.criterion_key, v.value_num) for v in before.criteria
        }


def test_daily_csv(tmp_path: Path, make_entry) -> None:
    path = tmp_path / "jours.csv"
    CsvExporter(ExporterConfig(), "Europe/Paris").export_daily(summarize_days(_entries(make_entry)), path)
    rows = _read_csv(path)
    assert list(rows[0]) == [c.value for c in DailyColumn]
    assert [(r["date"], r["nb_notes"], r["bonheur_moyen"]) for r in rows] == [
        ("2026-12-01", "3", "5.33"),
        ("2026-12-02", "1", "6"),
    ]
